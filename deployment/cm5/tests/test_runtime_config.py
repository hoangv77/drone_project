import configparser
import json
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

CM5 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CM5))
from runtime_config import parse, check_release, check_device, H743_COMMIT

BASE = 'PX4_COMPATIBILITY_PROFILE=modern_px4\nROS_DOMAIN_ID=42\nPX4_TRANSPORT=udp\nPX4_AGENT_UDP_PORT=8888\n'


class ConfigurationTests(unittest.TestCase):
    def test_literal_only_and_duplicate_or_unknown_keys(self):
        for addition in ['LD_PRELOAD=/tmp/library', 'ROS_DOMAIN_ID=43', 'X=$(touch /tmp/cm5-injection)',
                         'PX4_SERIAL_DEVICE=`id`', 'export X=1', 'PX4_SERIAL_DEVICE="/dev/px4"']:
            with self.subTest(addition=addition), self.assertRaises(ValueError):
                parse(BASE + addition)

    def test_transport_and_ranges(self):
        for text in [BASE.replace('8888', '65536'), BASE.replace('8888', '1023'),
                     BASE.replace('42', '100'), BASE.replace('42', '01'), BASE.replace('udp', 'auto'),
                     BASE.replace('udp', 'serial') + 'PX4_SERIAL_DEVICE=/dev/../etc/passwd\nPX4_BAUD_RATE=921600\n']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse(text)
        serial = BASE.replace('udp', 'usb') + 'PX4_SERIAL_DEVICE=/dev/serial/by-id/operator-selected\nPX4_BAUD_RATE=921600\n'
        self.assertEqual(parse(serial)['PX4_TRANSPORT'], 'usb')

    def test_existing_profiles_preserved_and_h743_is_explicit(self):
        for profile in ['modern_px4', 'legacy_1_14_passive']:
            self.assertEqual(parse(BASE.replace('modern_px4', profile))['DRONE_HARDWARE_PROFILE'], 'generic')
        self.assertEqual(parse(BASE + 'DRONE_HARDWARE_PROFILE=h743_v2')['DRONE_HARDWARE_PROFILE'], 'h743_v2')
        with self.assertRaises(ValueError):
            parse(BASE.replace('modern_px4', 'legacy_1_14_passive') + 'DRONE_HARDWARE_PROFILE=h743_v2')

    def test_h743_exact_release_pin_and_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / 'schema.json'
            manifest.write_text(json.dumps(dict(compatibility_profile='modern_px4', firmware_commit=H743_COMMIT)))
            check_release(root, 'h743_v2', 'modern_px4')
            with self.assertRaises(ValueError):
                check_release(root, 'h743_v2', 'modern_px4', '0' * 40)
            for profile, pin in [('modern_px4', '0' * 40), ('legacy_1_14_passive', H743_COMMIT)]:
                manifest.write_text(json.dumps(dict(compatibility_profile=profile, firmware_commit=pin)))
                with self.assertRaises(ValueError):
                    check_release(root, 'h743_v2', profile)
            manifest.unlink()
            with self.assertRaises(OSError):
                check_release(root, 'h743_v2', 'modern_px4')

    def test_device_missing_permissions_and_non_device(self):
        with patch('runtime_config.os.stat', side_effect=FileNotFoundError), self.assertRaisesRegex(ValueError, 'missing'):
            check_device('/dev/mock')
        with patch('runtime_config.os.stat', return_value=SimpleNamespace(st_mode=stat.S_IFREG)), self.assertRaisesRegex(ValueError, 'character'):
            check_device('/dev/mock')
        with patch('runtime_config.os.stat', return_value=SimpleNamespace(st_mode=stat.S_IFCHR)):
            with patch('runtime_config.os.access', return_value=False), self.assertRaisesRegex(ValueError, 'dialout'):
                check_device('/dev/mock')
            with patch('runtime_config.os.access', return_value=True):
                check_device('/dev/mock')

    def test_units_bounded_independent_passive_stack(self):
        for name in ('agent', 'stack'):
            config = configparser.ConfigParser()
            config.read(CM5 / f'systemd/drone-{name}.service')
            self.assertEqual(config['Unit']['StartLimitBurst'], '3')
            self.assertEqual(config['Unit']['StartLimitIntervalSec'], '300')
            self.assertEqual(config['Service']['Restart'], 'on-failure')
            self.assertIn('activation.py boot', config['Service']['ExecStartPre'])
        self.assertEqual(config['Unit']['Wants'], 'drone-agent.service')
        self.assertEqual(config['Unit']['After'], 'drone-agent.service')
        self.assertNotIn('Requires', config['Unit'])


class PinnedH743SchemaTests(unittest.TestCase):
    def test_real_firmware_contract_without_compilation(self):
        import os
        import shutil
        import schema
        source = os.environ.get('PX4_H743_SOURCE')
        if not source:
            self.skipTest('PX4_H743_SOURCE required for pinned upstream schema archive')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            schema.prepare(root, source, H743_COMMIT, 'modern_px4')
            check_release(root, 'h743_v2', 'modern_px4')
            installed = root / 'install/share/px4_msgs'
            shutil.copytree(root / 'px4_msgs', installed)
            marker = root / 'install/share/px4_interface_node/compatibility_profile'
            marker.parent.mkdir(parents=True)
            marker.write_text('modern_px4\n')
            schema.verify(root, root / 'install', 'modern_px4', H743_COMMIT)
