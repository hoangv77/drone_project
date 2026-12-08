"""Portable unit checks and Linux shell transaction tests using isolated fixtures."""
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
from health import (delivered_samples, legacy_unavailable_unknown, telemetry_advancing,
                    verify_transport_xml)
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

    def test_discovery_alone_or_replayed_timestamps_cannot_pass(self):
        for writers, samples in ((1, []), (1, [5]), (1, [5, 5]), (1, [6, 5]),
                                  (1, [0, 5]), (0, [5, 6]), (2, [5, 6])):
            with self.subTest(writers=writers, samples=samples):
                self.assertFalse(delivered_samples(writers, samples))
        self.assertTrue(delivered_samples(1, [5, 6]))

    def test_legacy_unknown_telemetry_never_passes_as_valid(self):
        fields = dict(battery_fresh=False, battery_remaining=float('nan'),
                      land_detected_fresh=False, landed=False, ready_to_arm=False, command_pending=False,
                      gps_fresh=False, gps_valid=False,
                      local_position_fresh=False, position_valid=False)
        self.assertTrue(legacy_unavailable_unknown([SimpleNamespace(**fields)]))
        for name, value in (('battery_fresh', True), ('battery_remaining', 1.0),
                            ('land_detected_fresh', True), ('landed', True),
                            ('ready_to_arm', True), ('command_pending', True), ('gps_valid', True),
                            ('position_valid', True)):
            with self.subTest(field=name):
                self.assertFalse(legacy_unavailable_unknown(
                    [SimpleNamespace(**dict(fields, **{name: value}))]))

    def test_legacy_xml_references_only_udp_and_rejects_misconfiguration(self):
        original = CM5 / 'config/fastdds-legacy.xml'
        verify_transport_xml(original)
        with tempfile.TemporaryDirectory() as work:
            profile = Path(work) / 'fastdds.xml'
            with self.assertRaises(FileNotFoundError):
                verify_transport_xml(profile)
            for source, replacement in (('UDPv4', 'SHM'), ('false', 'true'),
                                        ('<transport_id>legacy_udp</transport_id></userTransports>',
                                         '<transport_id>other</transport_id></userTransports>')):
                profile.write_text(original.read_text().replace(source, replacement))
                with self.subTest(value=replacement), self.assertRaises(ValueError):
                    verify_transport_xml(profile)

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
            self.assertIn('Restart=always\n', unit)
            self.assertIn('RestartSec=5s\n', unit)
            self.assertIn('User=drone-runtime\n', unit)
        self.assertIn('After=drone-agent.service\n', unit)
        dropin = (CM5 / 'systemd/legacy/phase7b-network.conf').read_text()
        for setting in ('BindsTo', 'After', 'JoinsNamespaceOf'):
            self.assertIn(f'{setting}=drone-dds-net.service\n', dropin)
        self.assertIn('PrivateNetwork=yes\n', dropin)
        anchor = (CM5 / 'systemd/legacy/drone-dds-net.service').read_text()
        self.assertIn('PrivateNetwork=yes\n', anchor)
        self.assertIn('dev lo up multicast on\n', anchor)
        tmp = (CM5 / 'systemd/legacy/phase7b-stack-tmp.conf').read_text()
        self.assertNotIn('ReadWritePaths=', tmp)
        self.assertIn('RuntimeDirectory=drone-stack-tmp\n', tmp)
        self.assertIn('RuntimeDirectoryMode=0700\n', tmp)
        self.assertIn('Environment=TMPDIR=/run/drone-stack-tmp\n', tmp)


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
        for name in ('lib.sh', 'run.sh', 'update.sh'):
            fixture = (CM5 / name).read_text().replace('/opt/drone', str(self.opt))
            fixture = fixture.replace('/etc/drone', str(self.etc))
            fixture = fixture.replace('/etc/os-release', str(self.etc / 'os-release'))
            fixture = fixture.replace('/opt/ros/humble', str(self.work / 'ros'))
            (self.work / name).write_text(fixture)
        (self.etc / 'os-release').write_text('ID=ubuntu\nVERSION_ID=22.04\n')
        (self.etc / 'fastdds.xml').touch()
        shutil.copytree(CM5 / 'config', self.work / 'config')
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
        result = self.shell('-c', '. ./lib.sh; require_platform')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Expected Ubuntu 22.04', result.stderr)

    def test_arm64_kernel_and_userspace_required(self):
        self.assertEqual(self.shell('-c', '. ./lib.sh; require_platform').returncode, 0)
        for command, wrong, correct in (('uname', 'x86_64', 'aarch64'), ('dpkg', 'amd64', 'arm64')):
            self.stub(command, f'echo {wrong}')
            result = self.shell('-c', '. ./lib.sh; require_platform')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Expected ARM64', result.stderr)
            self.stub(command, f'echo {correct}')

    def test_missing_dependency(self):
        result = self.shell('-c', '. ./lib.sh; need absent-drone-command')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing absent-drone-command', result.stderr)

    def test_runtime_profile_requires_explicit_supported_selection(self):
        for profile, domain, accepted in ((None, '42', False), ('auto', '42', False),
                                          ('modern_px4', '42', True), ('modern_px4', '0', False),
                                          ('legacy_1_14_passive', '42', False),
                                          ('legacy_1_14_passive', '0', True),
                                          ('legacy_1_14_passive', '', False)):
            with self.subTest(profile=profile, domain=domain):
                setting = f'PX4_COMPATIBILITY_PROFILE={profile}\n' if profile else ''
                (self.etc / 'drone.env').write_text(
                    f'ROS_DOMAIN_ID={domain}\nPX4_TRANSPORT=serial\n' + setting)
                result = self.shell('-c', '. ./lib.sh; load_runtime_config')
                self.assertEqual(result.returncode == 0, accepted, result.stderr)

    def test_legacy_roles_share_domain_and_udp_but_only_ros_loads_xml(self):
        (self.etc / 'drone.env').write_text(
            'PX4_COMPATIBILITY_PROFILE=legacy_1_14_passive\nROS_DOMAIN_ID=0\nPX4_TRANSPORT=serial\n')
        for role in ('agent', 'stack'):
            result = self.shell('-c', '. ./lib.sh; load_runtime_config "$1"; env', '_', role)
            self.assertEqual(result.returncode, 0, result.stderr)
            env = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
            for key, value in dict(ROS_DOMAIN_ID='0', ROS_LOCALHOST_ONLY='0', SKIP_DEFAULT_XML='1',
                                   FASTDDS_BUILTIN_TRANSPORTS='UDPv4',
                                   RMW_IMPLEMENTATION='rmw_fastrtps_cpp').items():
                self.assertEqual(env[key], value)
            if role == 'agent':
                self.assertNotIn('FASTRTPS_DEFAULT_PROFILES_FILE', env)
            else:
                self.assertEqual(env['FASTRTPS_DEFAULT_PROFILES_FILE'],
                                 str(self.work / 'config/fastdds-legacy.xml'))
        (self.work / 'config/fastdds-legacy.xml').unlink()
        self.assertIn('Missing release DDS profile',
                      self.shell('-c', '. ./lib.sh; load_runtime_config stack').stderr)

    def test_legacy_network_rejects_any_extra_interface(self):
        self.stub('ip', """
if [[ $1 == -4 ]]; then
    echo '1: lo inet 127.0.0.1/8 scope host lo'
else
    echo '1: lo: <LOOPBACK,UP,LOWER_UP,MULTICAST> mtu 65536'
fi
""")
        check = '. ./lib.sh; PX4_COMPATIBILITY_PROFILE=legacy_1_14_passive; require_legacy_network'
        self.assertEqual(self.shell('-c', check).returncode, 0)
        self.stub('ip', """
echo '1: lo: <LOOPBACK,UP,LOWER_UP,MULTICAST> mtu 65536'
echo '2: eth0: <BROADCAST,MULTICAST,UP> mtu 1500'
""")
        self.assertIn('requires only loopback', self.shell('-c', check).stderr)

    def test_legacy_units_require_private_anchor_and_stack_tmp(self):
        check = '. ./lib.sh; PX4_COMPATIBILITY_PROFILE="$1"; check_runtime_units'
        self.stub('systemctl', """
case "$3" in
    PrivateNetwork|ProtectHome) echo yes ;;
    PrivateTmp) echo "${TEST_PRIVATE_TMP:-yes}" ;;
    ProtectSystem) echo strict ;;
    RuntimeDirectory) echo "${TEST_RUNTIME_DIR-drone-stack-tmp}" ;;
    RuntimeDirectoryMode) echo "${TEST_RUNTIME_MODE-0700}" ;;
    Environment) echo "ROS_LOG_DIR=/var/lib/drone-runtime/log ${TEST_TMP_ENV-TMPDIR=/run/drone-stack-tmp}" ;;
    JoinsNamespaceOf|BindsTo|After) echo drone-dds-net.service ;;
esac
""")
        self.assertEqual(self.shell('-c', check, '_', 'legacy_1_14_passive').returncode, 0)
        self.assertIn('Remove the Phase 7B',
                      self.shell('-c', check, '_', 'modern_px4').stderr)
        for override in ('TEST_RUNTIME_DIR=', 'TEST_RUNTIME_MODE=0755', 'TEST_TMP_ENV=TMPDIR=/tmp'):
            with self.subTest(override=override):
                result = self.shell('-c', 'export "$2"; ' + check,
                                    '_', 'legacy_1_14_passive', override)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('stack temporary-directory drop-in', result.stderr)
        result = self.shell('-c', 'export TEST_PRIVATE_TMP=no; ' + check,
                            '_', 'legacy_1_14_passive')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Keep PrivateTmp=yes', result.stderr)
        self.stub('systemctl', 'exit 1')
        self.assertIn('private network anchor',
                      self.shell('-c', check, '_', 'legacy_1_14_passive').stderr)

    def agent(self, transport, body):
        (self.work / 'ros').mkdir()
        (self.work / 'ros/setup.bash').touch()
        (self.etc / 'drone.env').write_text(
            'PX4_COMPATIBILITY_PROFILE=modern_px4\n'
            f'ROS_DOMAIN_ID=42\nPX4_TRANSPORT={transport}\n'
            'PX4_SERIAL_DEVICE=/dev/nonexistent-cm5-test\nPX4_AGENT_UDP_PORT=8888\n')
        path = self.opt / 'agent-v2.4.2/bin'
        path.mkdir(parents=True)
        agent = path / 'MicroXRCEAgent'
        agent.write_text('#!/bin/bash\n' + body + '\n')
        agent.chmod(0o755)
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
        self.assertEqual(self.shell('-c', f'. ./lib.sh; install_default default "{destination}"').returncode, 0)
        self.assertEqual(destination.read_text(), 'default\n')
        destination.write_text('operator edit\n')
        self.assertEqual(self.shell('-c', f'. ./lib.sh; install_default default "{destination}"').returncode, 0)
        self.assertEqual(destination.read_text(), 'operator edit\n')

    def test_failed_update_health_check_rolls_back_running_services(self):
        self.exercise_failed_update('modern_px4', 'passive')

    def test_failed_legacy_sample_gate_rolls_back_running_services(self):
        self.exercise_failed_update('legacy_1_14_passive', 'transport')

    def exercise_failed_update(self, profile, mode):
        domain = 0 if profile == 'legacy_1_14_passive' else 42
        (self.etc / 'drone.env').write_text(
            f'PX4_COMPATIBILITY_PROFILE={profile}\nROS_DOMAIN_ID={domain}\n'
            'PX4_TRANSPORT=serial\nPX4_SERIAL_DEVICE=/dev/null\nPX4_BAUD_RATE=921600\n')
        old = self.opt / 'releases/old'
        old.mkdir()
        current = self.opt / 'state/current'
        current.symlink_to(old, target_is_directory=True)
        (old / 'verified').touch()
        recovery = self.opt / 'recovery'
        recovery.mkdir()
        (recovery / 'activation.py').write_text(
            (CM5 / 'activation.py').read_text().replace('/opt/drone', str(self.opt)))
        import json
        (self.opt / 'state/activation.json').write_text(json.dumps(
            dict(phase='verified', previous=None, candidate=str(old))))

        candidate = self.opt / 'releases/candidate'
        scripts = candidate / 'source/deployment/cm5'
        scripts.mkdir(parents=True)
        (candidate / 'verified').touch()
        (candidate / 'commit').write_text('candidate\n')
        shutil.copytree(CM5 / 'config', scripts / 'config')
        (scripts / 'verify.sh').write_text(
            'echo "verify $1" >> "$TEST_LOG"\n[[ "$1" == build || "$1" == config ]]\n')
        self.stub('ip', """
if [[ $1 == -4 ]]; then
    echo '1: lo inet 127.0.0.1/8 scope host lo'
else
    echo '1: lo: <LOOPBACK,UP,MULTICAST> mtu 65536'
fi
""")
        self.stub('fuser', 'exit 1')
        self.stub('systemctl', 'echo "$* $(readlink "' + str(current) + '")" >> "$TEST_LOG"\n'
                               'if [[ $* == *ExecStartPre* ]]; then echo "' + str(recovery / 'activation.py') +
                               f' boot"; elif [[ $* == *MainPID* ]]; then echo {os.getpid()}; '
                               'elif [[ $1 == show ]]; then echo active; fi')
        result = self.shell('update.sh', '--activate', str(candidate))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(current.resolve(), old)
        self.assertIn('rollback completed', result.stdout)
        calls = (self.work / 'calls').read_text()
        self.assertIn(f'verify {mode}', calls)
        self.assertIn(f'start drone-stack {candidate}', calls)
        self.assertIn(f'start drone-agent drone-stack {old}', calls)


if __name__ == '__main__':
    unittest.main()
