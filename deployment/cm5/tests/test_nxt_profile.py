"""Nxt-Dual identity isolation and exact source-backed stable contract regressions."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import schema
import test_schema_profiles


class NxtIdentityTests(unittest.TestCase):
    def test_board_identity_is_separate_from_shared_schemas(self):
        nxt = schema.stable_contract(schema.NXT_PROFILE)
        corvon = schema.h743_contract()
        self.assertEqual(nxt['board_id'], 1013)
        self.assertEqual(nxt['board_target'], 'hkust_nxt-dual_default')
        self.assertEqual(nxt['px4_msgs_schemas'], corvon['px4_msgs_schemas'])
        self.assertEqual(nxt['dds'], corvon['dds'])
        self.assertNotEqual(nxt['firmware_asset'], corvon['firmware_asset'])
        self.assertTrue(any('timer_config.cpp' in p for p in schema.board_inputs(schema.NXT_PROFILE)))
        for revision in ('v1.18.0', schema.LEGACY_COMMIT, '0' * 40):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                schema.check_profile(schema.NXT_PROFILE, revision)

    def test_dds_v3_rejected_for_nxt(self):
        with self.assertRaisesRegex(ValueError, 'Incompatible DDS'):
            schema.check_transport(schema.NXT_PROFILE, 3, True, '2.4.2',
                schema.h743_contract()['dds']['agent_commit'], 'humble', '2.6.12', '1.0.29')

    def test_asset_identity_cannot_use_corvon_board(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'wrong.px4'
            path.write_text(json.dumps(dict(board_id=1229, git_hash=schema.H743_COMMIT,
                                            git_identity='v1.18.0')))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                schema.check_firmware_asset(path, schema.NXT_PROFILE)
            with patch.object(schema, 'digest', return_value=schema.stable_contract(
                    schema.NXT_PROFILE)['firmware_asset']['sha256']):
                with self.assertRaisesRegex(ValueError, 'identity'):
                    schema.check_firmware_asset(path, schema.NXT_PROFILE)


class NxtFirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get('PX4_NXT_SOURCE')
        if not source:
            raise unittest.SkipTest('PX4_NXT_SOURCE required: exact official firmware Git objects')
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name) / 'release'
        cls.base.mkdir()
        schema.prepare(cls.base, source, schema.H743_COMMIT, schema.NXT_PROFILE)
        test_schema_profiles.FirmwareTests.install(cls.base, schema.NXT_PROFILE)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'release'
        shutil.copytree(self.base, self.root)

    def verify(self, profile=schema.NXT_PROFILE):
        schema.verify(self.root, self.root / 'install', profile, schema.H743_COMMIT)

    def test_exact_source_and_installed_contract(self):
        self.verify()
        schema.check_message_schemas(self.root / 'px4_msgs', schema.NXT_PROFILE)
        self.assertEqual(len(schema.schema_hashes(self.root / 'px4_msgs')), 261)

    def test_wrong_board_profile_rejected(self):
        with self.assertRaisesRegex(ValueError, 'profile differs'):
            self.verify(schema.H743_PROFILE)

    def test_board_source_mutation_rejected_even_with_rewritten_manifest(self):
        path = self.root / 'firmware/boards/hkust/nxt-dual/src/timer_config.cpp'
        path.write_bytes(path.read_bytes() + b'\n// changed\n')
        manifest_path = self.root / 'schema.json'
        manifest = json.loads(manifest_path.read_text())
        manifest['firmware_inputs'] = schema.firmware_inputs(self.root / 'firmware', schema.NXT_PROFILE)
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'exact .* firmware contract'):
            self.verify()

    def test_message_mutation_rejected(self):
        path = self.root / 'install/share/px4_msgs/msg/VehicleCommandAck.msg'
        path.write_bytes(path.read_bytes() + b'\nbool unexpected\n')
        with self.assertRaisesRegex(ValueError, 'Installed px4_msgs differ'):
            self.verify()

    def test_official_messages(self):
        source = os.environ.get('PX4_H743_MSGS_SOURCE')
        if not source:
            self.skipTest('PX4_H743_MSGS_SOURCE required')
        schema.check_messages(source, schema.H743_MSGS_COMMIT, schema.NXT_PROFILE)

    def test_complete_interface_delta_is_reproducible(self):
        source = os.environ.get('PX4_LEGACY_SOURCE')
        if not source:
            self.skipTest('PX4_LEGACY_SOURCE required')
        with tempfile.TemporaryDirectory() as directory:
            legacy = Path(directory)
            schema.prepare(legacy, source, schema.LEGACY_COMMIT, 'legacy_1_14_passive')
            delta = schema.message_delta(legacy / 'px4_msgs', self.root / 'px4_msgs', True)
            recorded = json.loads((Path(schema.__file__).parent /
                                   'nxt_dual_1_18_message_delta.json').read_text())
            self.assertEqual(len(delta['messages']), 14)
            self.assertEqual(json.loads(json.dumps(delta)), recorded)


if __name__ == '__main__':
    unittest.main()
