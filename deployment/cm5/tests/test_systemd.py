"""Opt-in systemd checks using disposable services."""
import configparser
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from uuid import uuid4

CM5 = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get('CM5_TEST_SYSTEMD') == '1', 'requires systemd user manager')
class SystemdTests(unittest.TestCase):
    def test_failed_process_restarts_with_unit_policy(self):
        config = configparser.ConfigParser()
        config.read(CM5 / 'systemd/drone-agent.service')
        unit = f'cm5-agent-restart-test-{uuid4().hex}.service'
        self.addCleanup(subprocess.run, ['systemctl', '--user', 'stop', unit], check=False)
        subprocess.run([
            'systemd-run', '--user', '--quiet', f'--unit={unit}',
            '--property=Type=exec', '--property=StartLimitIntervalSec=0',
            f'--property=Restart={config["Service"]["Restart"]}',
            f'--property=RestartSec={config["Service"]["RestartSec"]}',
            '/bin/false',
        ], check=True, timeout=10)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            count = subprocess.check_output(
                ['systemctl', '--user', 'show', '-p', 'NRestarts', '--value', unit], text=True)
            if int(count) > 0:
                return
            time.sleep(0.25)
        self.fail('systemd did not restart the failed process')


@unittest.skipUnless(os.environ.get('CM5_TEST_SYSTEMD_TMP') == '1',
                     'requires an opt-in root systemd namespace test')
class SystemdTemporaryFilesTest(unittest.TestCase):
    def test_stack_can_write_launch_parameters_in_legacy_dds_namespace(self):
        self.assertEqual(os.geteuid(), 0, 'Run this opt-in test with sudo')
        unit_dir = CM5 / 'systemd'
        stack = configparser.ConfigParser()
        stack.read([unit_dir / 'drone-stack.service', unit_dir / 'legacy/phase7b-network.conf'])
        tmp = configparser.ConfigParser()
        self.assertTrue(tmp.read(unit_dir / 'legacy/phase7b-stack-tmp.conf'))
        anchor = configparser.ConfigParser(strict=False)
        anchor.read(unit_dir / 'legacy/drone-dds-net.service')
        prefix = f'cm5-tmp-test-{uuid4().hex}'
        anchor_unit = f'{prefix}-net.service'
        probe_unit = f'{prefix}-stack.service'
        self.addCleanup(subprocess.run, ['systemctl', 'stop', probe_unit, anchor_unit],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        check=False, timeout=10)
        subprocess.run([
            'systemd-run', '--quiet', '--collect', f'--unit={anchor_unit}', '--property=Type=exec',
            *(f'--property={key}={anchor["Service"][key]}' for key in
              ('PrivateNetwork', 'ProtectSystem', 'ProtectHome', 'NoNewPrivileges')),
            '/usr/bin/sleep', '60',
        ], check=True, timeout=10)
        pid = subprocess.check_output(
            ['systemctl', 'show', '-p', 'MainPID', '--value', anchor_unit], text=True).strip()
        namespace = os.readlink(f'/proc/{pid}/ns/net')
        self.assertNotEqual(namespace, os.readlink('/proc/self/ns/net'))

        settings = ('Type', 'User', 'PrivateTmp', 'ProtectSystem', 'ProtectHome',
                    'NoNewPrivileges', 'PrivateNetwork', 'ReadWritePaths')
        self.assertEqual(tmp["Service"]["Environment"],
                         f'TMPDIR=/run/{tmp["Service"]["RuntimeDirectory"]}')
        probe_tmp = f'/run/{prefix}'
        with tempfile.NamedTemporaryFile(dir='/tmp', prefix=prefix) as host_file:
            subprocess.run([
                'systemd-run', '--quiet', '--wait', '--pipe', '--collect', f'--unit={probe_unit}',
                f'--property=After={anchor_unit}', f'--property=BindsTo={anchor_unit}',
                f'--property=JoinsNamespaceOf={anchor_unit}',
                *(f'--property={key}={stack["Service"][key]}' for key in settings),
                f'--property=RuntimeDirectory={prefix}',
                f'--property=RuntimeDirectoryMode={tmp["Service"]["RuntimeDirectoryMode"]}',
                f'--setenv=TMPDIR={probe_tmp}',
                '/usr/bin/python3', '-I', '-c', """
import os
from pathlib import Path
import stat
import sys
import tempfile

assert os.readlink('/proc/self/ns/net') == sys.argv[1], 'DDS namespace was not joined'
manager_tmp = Path(sys.argv[2])
assert not manager_tmp.exists() or os.statvfs('/tmp').f_flag & os.ST_RDONLY, (
    'System manager /tmp is exposed and writable inside the service')
assert os.statvfs('/etc').f_flag & os.ST_RDONLY, '/etc is writable in the service'
private_tmp = Path(sys.argv[3])
info = private_tmp.stat()
assert info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700, info
with tempfile.NamedTemporaryFile(suffix='.yaml') as params:
    assert Path(params.name).parent == private_tmp, params.name
    params.write(b'test: true')
    params.seek(0)
    assert params.read() == b'test: true'
""", namespace, host_file.name, probe_tmp,
            ], check=True, timeout=20)
