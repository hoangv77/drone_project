"""Optional restart test using a temporary service in the current user manager."""
import configparser
import os
from pathlib import Path
import subprocess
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
        self.addCleanup(subprocess.run, ['systemctl', '--user', 'reset-failed', unit], check=False)
        self.addCleanup(subprocess.run, ['systemctl', '--user', 'stop', unit], check=False)
        subprocess.run([
            'systemd-run', '--user', '--quiet', f'--unit={unit}',
            '--property=Type=exec', '--property=StartLimitIntervalSec=300', '--property=StartLimitBurst=3',
            f'--property=Restart={config["Service"]["Restart"]}',
            f'--property=RestartSec={config["Service"]["RestartSec"]}',
            '/bin/false',
        ], check=True, timeout=10)
        deadline = time.monotonic() + 70
        limited_since = None
        while time.monotonic() < deadline:
            count = subprocess.check_output(
                ['systemctl', '--user', 'show', '-p', 'NRestarts', '--value', unit], text=True)
            state = subprocess.check_output(
                ['systemctl', '--user', 'show', '-p', 'Result', '--value', unit], text=True).strip()
            active = subprocess.check_output(
                ['systemctl', '--user', 'show', '-p', 'ActiveState', '--value', unit], text=True).strip()
            self.assertLessEqual(int(count), 3, 'unbounded restart loop')
            if active == 'failed' and int(count) == 3:
                limited_since = limited_since or time.monotonic()
                # Jammy systemd can retain Result=exit-code after a start limit.
                # Prove the terminal failed state persists beyond RestartSec.
                if time.monotonic() - limited_since >= 16:
                    return
            else:
                limited_since = None
            time.sleep(0.25)
        self.fail('systemd did not stop retries at the configured start limit')
