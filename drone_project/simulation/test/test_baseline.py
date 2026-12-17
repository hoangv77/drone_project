import json
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import baseline_env as env
import baseline_smoke as smoke


class BaselineTests(unittest.TestCase):
    def rows(self):
        return [dict(timestamp_us=1000000+i*100000, wall_ns=(1000000+i*100000)*1000+1000000,
                     monotonic_ns=2000000000+i*100000000, publishers=1) for i in range(10)]

    def test_translated_telemetry_requires_fresh_advancing_single_source(self):
        rows = self.rows(); end = rows[-1]['monotonic_ns']
        self.assertTrue(smoke.validate_stream(rows, end))
        for key, value in [('timestamp_us', 0), ('timestamp_us', 999999999),
                           ('publishers', 0), ('publishers', 2), ('wall_ns', 999999999999),
                           ('timestamp_us', 1.0)]:
            changed = [dict(row) for row in rows]; changed[4][key] = value
            with self.subTest(key=key, value=value):
                self.assertFalse(smoke.validate_stream(changed, end))
        self.assertFalse(smoke.validate_stream(rows, end+2000000001))
        self.assertFalse(smoke.validate_stream(rows[:2], end))
        rows[5]['timestamp_us'] = rows[4]['timestamp_us']
        self.assertFalse(smoke.validate_stream(rows, end))

    def test_schema_identity_and_versioned_topic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); px4 = root/'px4'; prefix = root/'overlay'
            source = px4/'msg/versioned/VehicleStatus.msg'
            installed = prefix/'share/px4_msgs/msg/VehicleStatus.msg'
            source.parent.mkdir(parents=True); installed.parent.mkdir(parents=True)
            text = 'uint32 MESSAGE_VERSION = 4\nuint64 timestamp\n'
            source.write_text(text); installed.write_text(text)
            self.assertEqual(smoke.schema_topic(px4, prefix, source.name, '/fmu/out/status'), '/fmu/out/status_v4')
            installed.write_text(text+'uint8 foreign_field\n')
            with self.assertRaisesRegex(RuntimeError, 'schema differs'):
                smoke.schema_topic(px4, prefix, source.name, '/fmu/out/status')

    def test_gazebo_clock_missing_future_stale_regression_and_gaps_fail(self):
        rows = [dict(sim_ns=i*100000000, receipt_monotonic_ns=1000000000+i*100000000)
                for i in range(10)]
        end = rows[-1]['receipt_monotonic_ns']
        self.assertTrue(smoke.validate_gazebo_clock(rows, end))
        self.assertFalse(smoke.validate_gazebo_clock([], end))
        self.assertFalse(smoke.validate_gazebo_clock(rows, end-1))
        self.assertFalse(smoke.validate_gazebo_clock(rows, end+2000000001))
        for key, value in [('sim_ns', 0), ('receipt_monotonic_ns', 9999999999)]:
            changed = [dict(r) for r in rows]; changed[5][key] = value
            self.assertFalse(smoke.validate_gazebo_clock(changed, end))

    def test_wrong_firmware_dirty_or_incomplete_submodules_refuse(self):
        for results in (['0'*40], ['a'*40, ' M message'], ['a'*40, '', '-bad submodule'],
                        ['a'*40, '', '+bad submodule']):
            with self.subTest(results=results), patch.object(env, 'command', side_effect=results):
                with self.assertRaises(RuntimeError):
                    env.source_identity(Path('/source'), 'a'*40)

    def test_network_must_be_loopback_only_and_no_other_sitl(self):
        for links in ([], [dict(ifname='lo', flags=[])],
                      [dict(ifname='lo', flags=['UP']), dict(ifname='eth0', flags=['UP'])]):
            with patch.object(smoke, 'command', return_value=json.dumps(links)), self.assertRaises(RuntimeError):
                smoke.loopback_only()
        with patch.object(smoke, 'command', return_value=json.dumps([dict(ifname='lo', flags=['UP'])])), \
             patch.object(smoke.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)), \
             self.assertRaisesRegex(RuntimeError, 'Another PX4'):
            smoke.loopback_only()

    def test_failed_preflight_retains_false_report_without_spawning(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)/'evidence'
            with patch.object(sys, 'argv', ['smoke', '--baseline', 'rollback', '--px4', tmp,
                    '--agent-source', tmp, '--agent', tmp, '--diagnostic-existing-build', '--output', str(output)]), \
                 patch.object(smoke, 'loopback_only'), \
                 patch.object(smoke, 'inspect', return_value=dict(passed=False)), \
                 patch.object(smoke.subprocess, 'Popen') as spawn:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(smoke.main(), 1)
                spawn.assert_not_called()
            report = json.loads((output/'smoke.json').read_text())
            for key in ('passive_checks_passed', 'environment_qualified', 'flight_qualified', 'shutdown_passed'):
                self.assertFalse(report[key])
            self.assertIn('Dependency preflight failed', report['error'])
            self.assertTrue((output/'preflight.json').exists())

    def test_failed_setup_preserves_logs_and_cannot_reuse_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'new'
            with patch.object(env.subprocess, 'run', side_effect=subprocess.CalledProcessError(2, 'git')):
                with self.assertRaises(subprocess.CalledProcessError):
                    env.provision('rollback', target)
            report = json.loads((target/'setup.json').read_text())
            self.assertFalse(report['passed'])
            self.assertTrue((target/'setup.log').exists())
            with self.assertRaises(FileExistsError):
                env.provision('rollback', target)

    def test_manifest_uses_full_commits_and_preserves_rollback(self):
        pins = env.selected('rollback')
        self.assertEqual(pins['px4']['commit'], '97a3c7f01793e2b0b9e5a30425b8e88e69741f27')
        for name in json.loads(env.MANIFEST.read_text())['baselines']:
            env.selected(name)

    def test_explicit_gazebo_configuration_ignores_local_overrides(self):
        variables = dict(GZ_PARTITION='unique', ROS_DOMAIN_ID='87',
                         GZ_SIM_SERVER_CONFIG_PATH='/home/hidden/config',
                         PX4_PARAM_COM_ARM_WO_GPS='1', IGN_GAZEBO_RESOURCE_PATH='/foreign')
        result = smoke.simulation_environment(Path('/pinned'), variables)
        self.assertEqual(Path(result['GZ_SIM_SERVER_CONFIG_PATH']).as_posix(), '/pinned/src/modules/simulation/gz_bridge/server.config')
        self.assertEqual(result['PX4_GZ_STANDALONE'], '1')
        self.assertNotIn('PX4_PARAM_COM_ARM_WO_GPS', result)
        self.assertNotIn('IGN_GAZEBO_RESOURCE_PATH', result)

    def test_missing_or_foreign_message_definitions_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); firmware = root/'fw/msg'; messages = root/'msgs/msg'
            firmware.mkdir(parents=True); messages.mkdir(parents=True)
            (firmware/'Status.msg').write_text('uint64 timestamp\n')
            with self.assertRaisesRegex(RuntimeError, 'exactly match'):
                env.verify_messages(root/'fw', root/'msgs')
            (messages/'Status.msg').write_text('uint64 timestamp\n')
            self.assertEqual(len(env.verify_messages(root/'fw', root/'msgs')), 1)
            (messages/'Foreign.msg').write_text('bool foreign\n')
            with self.assertRaisesRegex(RuntimeError, 'exactly match'):
                env.verify_messages(root/'fw', root/'msgs')


if __name__ == '__main__':
    unittest.main()
