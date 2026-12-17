"""Portable unit checks and Linux shell transaction tests using isolated fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

CM5 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CM5))
from health import telemetry_advancing
from schema import prepare, validate_topics


class DataTests(unittest.TestCase):
    def test_missing_and_stale_telemetry(self):
        fresh = {name + '_fresh': True for name in (
            'status', 'land_detected', 'local_position', 'odometry', 'gps', 'battery', 'failsafe_flags')}
        first = SimpleNamespace(last_update_time=1, **fresh)
        last = SimpleNamespace(last_update_time=2, **fresh)
        self.assertFalse(telemetry_advancing([]))
        self.assertFalse(telemetry_advancing([first, first]))
        self.assertTrue(telemetry_advancing([first, last]))
        last.failsafe_flags_fresh = False
        self.assertFalse(telemetry_advancing([first, last]))

    def test_wrong_firmware_pin(self):
        try:
            import yaml
        except ImportError:
            self.skipTest('PyYAML required for firmware preparation')
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaisesRegex(ValueError, 'full lowercase'):
                prepare(Path(work), work, 'main')

    def test_wrong_dds_topic_type(self):
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaisesRegex(ValueError, 'vehicle_status'):
                validate_topics([{'topic': '/fmu/out/vehicle_status', 'type': 'wrong'}], Path(work))

    def test_wrong_topic_version(self):
        with tempfile.TemporaryDirectory() as work:
            staged = Path(work)
            (staged / 'msg').mkdir()
            (staged / 'msg/VehicleStatus.msg').write_text('uint32 MESSAGE_VERSION = 5\n')
            with self.assertRaisesRegex(ValueError, 'version 5, expected 4'):
                validate_topics([{'topic': '/fmu/out/vehicle_status',
                                  'type': 'px4_msgs::msg::VehicleStatus'}], staged)

    def test_units_retry_and_stack_starts_after_agent(self):
        for name in ('agent', 'stack'):
            unit = (CM5 / f'systemd/drone-{name}.service').read_text()
            self.assertIn('Restart=on-failure\n', unit)
            self.assertIn('StartLimitBurst=3\n', unit)
            self.assertIn('StartLimitIntervalSec=300\n', unit)
            self.assertIn('RestartSec=15s\n', unit)
            self.assertIn('User=drone-runtime\n', unit)
        self.assertIn('After=drone-agent.service\n', unit)


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux shell fixtures required')
class LinuxShellTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.opt = self.work / 'opt'
        self.etc = self.work / 'etc'
        self.bin = self.work / 'bin'
        for path in (self.bin, self.opt / 'state', self.opt / 'releases', self.etc):
            path.mkdir(parents=True)
        self.env = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}')
        self.env.pop('PX4_COMPATIBILITY_PROFILE', None)
        self.env['TEST_LOG'] = str(self.work / 'calls')
        for name in ('lib.sh', 'run.sh', 'update.sh', 'runtime_config.py'):
            fixture = (CM5 / name).read_text().replace('/opt/drone', str(self.opt))
            fixture = fixture.replace('/etc/drone', str(self.etc))
            fixture = fixture.replace('/etc/os-release', str(self.etc / 'os-release'))
            fixture = fixture.replace('/opt/ros/humble', str(self.work / 'ros'))
            (self.work / name).write_text(fixture)
        (self.etc / 'os-release').write_text('ID=ubuntu\nVERSION_ID=22.04\n')
        (self.etc / 'fastdds.xml').touch()
        self.stub('uname', 'echo aarch64')
        self.stub('dpkg', 'echo arm64')
        self.stub('sudo', 'exec "$@"')

    def stub(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/bash\n' + body + '\n')
        path.chmod(0o755)

    def shell(self, *args):
        return subprocess.run(['bash', *args], cwd=self.work, env=self.env,
                              text=True, capture_output=True, timeout=15)

    def test_unsupported_os(self):
        (self.etc / 'os-release').write_text('ID=debian\nVERSION_ID=12\n')
        result = self.shell('-c', 'here=.; . ./lib.sh; require_platform')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Expected Ubuntu 22.04', result.stderr)

    def test_arm64_kernel_and_userspace_required(self):
        self.assertEqual(self.shell('-c', 'here=.; . ./lib.sh; require_platform').returncode, 0)
        for command, wrong, correct in (('uname', 'x86_64', 'aarch64'), ('dpkg', 'amd64', 'arm64')):
            self.stub(command, f'echo {wrong}')
            result = self.shell('-c', 'here=.; . ./lib.sh; require_platform')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Expected ARM64', result.stderr)
            self.stub(command, f'echo {correct}')

    def test_humble_dds_abi_mismatch_is_rejected(self):
        self.stub('dpkg-query', 'if [[ $* == *fastrtps* ]]; then echo 2.6.12-jammy; else echo 1.0.29-jammy; fi')
        self.assertEqual(self.shell('-c', 'here=.; . ./lib.sh; require_dds_abi').returncode, 0)
        self.stub('dpkg-query', 'echo 3.0.0')
        result = self.shell('-c', 'here=.; . ./lib.sh; require_dds_abi')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Fast DDS 2.6.x', result.stderr)

    def test_missing_shared_library(self):
        self.stub('ldd', 'echo "libmissing.so => not found"')
        result = self.shell('-c', 'here=.; . ./lib.sh; require_libraries /trusted/mock')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing shared libraries', result.stderr)
        self.stub('ldd', 'echo "wrong executable format"; exit 1')
        self.assertNotEqual(self.shell('-c', 'here=.; . ./lib.sh; require_libraries /trusted/mock').returncode, 0)

    def test_agent_provenance_and_integrity(self):
        self.assertEqual(self.agent('udp', 'exit 0').returncode, 0)
        prefix = self.opt / 'agent-v2.4.2'
        (prefix / 'source.commit').write_text('wrong')
        result = self.shell('run.sh', 'agent')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('provenance', result.stderr)
        (prefix / 'source.commit').write_text('57d086216d01ec43121845d385894a25987f8a2c')
        (prefix / 'bin/MicroXRCEAgent').write_text('#!/bin/bash\nexit 0\n#changed')
        result = self.shell('run.sh', 'agent')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('integrity', result.stderr)

    def test_missing_dependency(self):
        result = self.shell('-c', 'here=.; . ./lib.sh; need absent-drone-command')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing absent-drone-command', result.stderr)

    def test_runtime_profile_requires_explicit_supported_selection(self):
        for profile in [None, 'auto', 'modern_px4', 'legacy_1_14_passive']:
            with self.subTest(profile=profile):
                setting = f'PX4_COMPATIBILITY_PROFILE={profile}\n' if profile else ''
                (self.etc / 'drone.env').write_text('ROS_DOMAIN_ID=42\nPX4_TRANSPORT=udp\nPX4_AGENT_UDP_PORT=8888\n' + setting)
                result = self.shell('-c', 'here=.; . ./lib.sh; load_runtime_config')
                if profile in ('modern_px4', 'legacy_1_14_passive'):
                    self.assertEqual(result.returncode, 0, result.stderr)
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Set explicit PX4_COMPATIBILITY_PROFILE', result.stderr)

    def agent(self, transport, body):
        (self.work / 'ros').mkdir()
        (self.work / 'ros/setup.bash').touch()
        (self.etc / 'drone.env').write_text(
            'PX4_COMPATIBILITY_PROFILE=modern_px4\n'
            f'ROS_DOMAIN_ID=42\nPX4_TRANSPORT={transport}\n'
            'PX4_SERIAL_DEVICE=/dev/nonexistent-cm5-test\nPX4_BAUD_RATE=921600\nPX4_AGENT_UDP_PORT=8888\n')
        path = self.opt / 'agent-v2.4.2/bin'
        path.mkdir(parents=True)
        agent = path / 'MicroXRCEAgent'
        agent.write_text('#!/bin/bash\n' + body + '\n')
        agent.chmod(0o755)
        (path.parent / 'source.commit').write_text('57d086216d01ec43121845d385894a25987f8a2c\n')
        import hashlib
        (path.parent / 'binary.sha256').write_text(hashlib.sha256(agent.read_bytes()).hexdigest() + '  bin/MicroXRCEAgent\n')
        self.stub('ldd', 'echo "libc.so => /lib/libc.so"')
        return self.shell('run.sh', 'agent')

    def test_missing_serial_device(self):
        result = self.agent('serial', 'echo started')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Serial device missing', result.stderr)
        self.assertNotIn('started', result.stdout)

    def test_agent_failure_propagates(self):
        result = self.agent('udp', '[[ "$*" == "udp4 -p 8888" ]] && exit 7')
        self.assertEqual(result.returncode, 7, result.stderr)

    def test_install_defaults_preserve_existing_configuration(self):
        destination = self.etc / 'drone.env'
        default = self.work / 'default'
        default.write_text('default\n')
        self.assertEqual(self.shell('-c', f'here=.; . ./lib.sh; install_default default "{destination}"').returncode, 0)
        self.assertEqual(destination.read_text(), 'default\n')
        destination.write_text('operator edit\n')
        self.assertEqual(self.shell('-c', f'here=.; . ./lib.sh; install_default default "{destination}"').returncode, 0)
        self.assertEqual(destination.read_text(), 'operator edit\n')

    def test_failed_update_health_check_rolls_back_running_services(self):
        self.exercise_failed_update('modern_px4', predecessor=True, running=True)

    def test_phase7b_stale_transport_rolls_back_to_verified_predecessor(self):
        self.exercise_failed_update('legacy_1_14_passive', predecessor=True, running=False)

    def test_phase7b_initial_startup_failure_leaves_no_startable_release(self):
        self.exercise_failed_update('legacy_1_14_passive', predecessor=False, running=False)

    def exercise_failed_update(self, profile, *, predecessor, running):
        (self.etc / 'drone.env').write_text(
            f'PX4_COMPATIBILITY_PROFILE={profile}\nROS_DOMAIN_ID=42\nPX4_TRANSPORT=udp\nPX4_AGENT_UDP_PORT=8888\n')
        old = self.opt / 'releases/old'
        current = self.opt / 'state/current'
        recovery = self.opt / 'recovery'
        recovery.mkdir()
        activation = recovery / 'activation.py'
        activation.write_text((CM5 / 'activation.py').read_text().replace('/opt/drone', str(self.opt)))
        journal = self.opt / 'state/activation.json'
        if predecessor:
            old.mkdir()
            (old / 'verified').touch()
            for name in ('commit', 'schema.json', 'install/local_setup.bash',
                         'source/deployment/cm5/run.sh', 'source/deployment/cm5/verify.sh'):
                target = old / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
            current.symlink_to(old, target_is_directory=True)
            journal.write_text(json.dumps(dict(phase='verified', previous=None, candidate=str(old))))

        candidate = self.opt / 'releases/candidate'
        scripts = candidate / 'source/deployment/cm5'
        scripts.mkdir(parents=True)
        (candidate / 'verified').touch()
        (candidate / 'commit').write_text('candidate\n')
        (candidate / 'schema.json').write_text(json.dumps(dict(compatibility_profile=profile, firmware_commit='0' * 40)))
        (candidate / 'install').mkdir()
        (candidate / 'install/local_setup.bash').touch()
        (scripts / 'run.sh').touch()
        (scripts / 'verify.sh').write_text(
            'echo "verify $1 $3" >> "$TEST_LOG"\n'
            'if [[ "$1" != build ]]; then echo "no advancing samples" >&2; exit 42; fi\n')
        start_status = 0 if predecessor else 43
        self.stub('systemctl',
                  f'echo "$* $(readlink "{current}")" >> "$TEST_LOG"\n'
                  f'if [[ $* == *ExecStartPre* ]]; then echo "{activation} boot"; '
                  f'elif [[ $1 == show ]]; then echo {"active" if running else "inactive"}; '
                  f'elif [[ $* == "start drone-stack" ]]; then exit {start_status}; fi')
        result = self.shell('update.sh', '--activate', str(candidate))
        self.assertEqual(result.returncode, 42 if predecessor else 43, result.stderr)
        self.assertIn('rollback completed', result.stdout)
        self.assertEqual(json.loads(journal.read_text()), dict(
            phase='rolled_back', candidate=str(candidate), previous=str(old) if predecessor else None))
        calls = (self.work / 'calls').read_text().splitlines()
        start_candidate = calls.index(f'start drone-stack {candidate}')
        stop_candidate = calls.index(f'stop drone-stack drone-agent {candidate}')
        self.assertLess(start_candidate, stop_candidate)
        if predecessor:
            self.assertEqual(current.resolve(), old)
            self.assertIn('no advancing samples', result.stderr)
            self.assertLess(start_candidate, calls.index(f'verify passive {profile}'))
        else:
            self.assertFalse(current.is_symlink())
            self.assertNotIn(f'verify passive {profile}', calls)
            boot = self.shell('-c', f'python3 -I "{activation}" boot')
            self.assertNotEqual(boot.returncode, 0)
            self.assertIn('No runtime-verified release', boot.stderr)
        if running:
            self.assertIn(f'start drone-agent drone-stack {old}', calls)
        else:
            self.assertFalse(any(call.startswith('start ') for call in calls[stop_candidate + 1:]))


if __name__ == '__main__':
    unittest.main()
