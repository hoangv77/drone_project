"""Pinned H743 refusals plus optional tests against real upstream Git objects."""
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


class H743IdentityTests(unittest.TestCase):
    def test_firmware_and_message_revisions_fail_closed(self):
        schema.check_profile(schema.H743_PROFILE, schema.H743_COMMIT)
        for revision in (schema.LEGACY_COMMIT, '0' * 40, 'v1.18.0', 'main'):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                schema.check_profile(schema.H743_PROFILE, revision)
        for revision in (schema.H743_COMMIT, '0' * 40, 'v1.18.0'):
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, 'px4_msgs revision'):
                schema.check_messages('.', revision, schema.H743_PROFILE)
        with self.assertRaises(ValueError):
            schema.check_profile('h743_v2')

    def test_client_agent_ros_and_dds_combinations(self):
        valid = dict(profile=schema.H743_PROFILE, client_major=2, use_dds_v3=False,
                     agent_version='2.4.2', agent_commit=schema.h743_contract()['dds']['agent_commit'],
                     ros_distro='humble', fastdds_version='2.6.12-1jammy', fastcdr_version='1.0.29-1jammy')
        schema.check_transport(**valid)
        for key, value in [('client_major', 3), ('use_dds_v3', True), ('agent_version', '3.0.2'),
                           ('agent_version', '2.4.3'), ('agent_commit', '0' * 40),
                           ('ros_distro', 'jazzy'), ('fastdds_version', '2.14.0'),
                           ('fastdds_version', '3.6.0'), ('fastcdr_version', '2.3.0')]:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, 'Incompatible DDS'):
                schema.check_transport(**{**valid, key: value})

    def test_missing_or_changed_agent_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(OSError):
                schema.check_agent_build(root)
            (root / 'bin').mkdir()
            (root / 'bin/MicroXRCEAgent').write_bytes(b'offline test binary')
            record = dict(agent_version='2.4.2', agent_commit=schema.h743_contract()['dds']['agent_commit'],
                          binary_sha256=schema.digest(root / 'bin/MicroXRCEAgent'),
                          system_fastdds=True, system_fastcdr=True)
            (root / 'agent-build.json').write_text(json.dumps(record))
            schema.check_agent_build(root)
            (root / 'bin/MicroXRCEAgent').write_bytes(b'replaced binary')
            with self.assertRaisesRegex(ValueError, 'provenance'):
                schema.check_agent_build(root)

    def test_wrong_firmware_asset_and_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            asset = Path(directory) / 'wrong.px4'
            asset.write_text(json.dumps(dict(board_id=1228, git_hash=schema.H743_COMMIT, git_identity='v1.18.0')))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                schema.check_firmware_asset(asset, schema.H743_PROFILE)
            # Isolate metadata validation from the independently checked digest.
            with patch.object(schema, 'digest', return_value=schema.h743_contract()['firmware_asset']['sha256']):
                with self.assertRaisesRegex(ValueError, 'identity'):
                    schema.check_firmware_asset(asset, schema.H743_PROFILE)

    def test_host_rejects_redirected_or_missing_dds_libraries(self):
        record = dict(agent_version='2.4.2', agent_commit=schema.h743_contract()['dds']['agent_commit'])
        valid = ('libfastrtps.so.2.6 => /opt/ros/humble/lib/libfastrtps.so.2.6 (0x1)\n'
                 'libfastcdr.so.1 => /opt/ros/humble/lib/libfastcdr.so.1 (0x2)\n')
        for libraries in (valid, valid.replace('/opt/ros/humble/lib/', '/usr/local/lib/'),
                          valid.replace('/opt/ros/humble/lib/libfastcdr.so.1 (0x2)', 'not found')):
            with self.subTest(libraries=libraries), patch.object(schema, 'check_agent_build', return_value=record), \
                    patch.dict(os.environ, ROS_DISTRO='humble'), \
                    patch.object(schema.subprocess, 'check_output', side_effect=['2.6.12', '1.0.29', libraries]):
                if libraries == valid:
                    schema.check_host_transport(Path('.'), schema.H743_PROFILE)
                else:
                    with self.assertRaises(ValueError):
                        schema.check_host_transport(Path('.'), schema.H743_PROFILE)


class H743FirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get('PX4_H743_SOURCE')
        if not source:
            raise unittest.SkipTest('PX4_H743_SOURCE required: exact upstream release Git source')
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name) / 'release'
        cls.base.mkdir()
        schema.prepare(cls.base, source, schema.H743_COMMIT, schema.H743_PROFILE)
        test_schema_profiles.FirmwareTests.install(cls.base, schema.H743_PROFILE)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'release'
        shutil.copytree(self.base, self.root)

    def verify(self):
        schema.verify(self.root, self.root / 'install', schema.H743_PROFILE, schema.H743_COMMIT)

    def test_exact_release_and_messages(self):
        self.verify()
        schema.check_message_schemas(self.root / 'install/share/px4_msgs', schema.H743_PROFILE)
        manifest = json.loads((self.root / 'schema.json').read_text())
        self.assertEqual(len(manifest['schemas']), 261)
        self.assertEqual(manifest['telemetry_message_versions']['VehicleStatus'], 4)
        self.assertEqual(manifest['telemetry_message_versions']['VehicleCommandAck'], 1)
        self.assertFalse(manifest['platform_contract']['physical_identity_confirmed'])

    def test_matching_upstream_px4_msgs(self):
        messages = os.environ.get('PX4_H743_MSGS_SOURCE')
        if not messages:
            self.skipTest('PX4_H743_MSGS_SOURCE required for official px4_msgs Git comparison')
        schema.check_messages(messages, schema.H743_MSGS_COMMIT, schema.H743_PROFILE)

    def test_recorded_message_delta_is_reproducible(self):
        legacy_source = os.environ.get('PX4_LEGACY_SOURCE')
        if not legacy_source:
            self.skipTest('PX4_LEGACY_SOURCE required for the real cross-version message delta')
        with tempfile.TemporaryDirectory() as directory:
            legacy = Path(directory)
            schema.prepare(legacy, legacy_source, schema.LEGACY_COMMIT, 'legacy_1_14_passive')
            actual = schema.message_delta(legacy / 'px4_msgs', self.root / 'px4_msgs')
            recorded = json.loads((Path(schema.__file__).parent / 'h743_v2_1_18_message_delta.json').read_text())
            self.assertEqual(json.loads(json.dumps(actual)), recorded)

    def test_missing_schema(self):
        for filename in ('VehicleStatus.msg', 'BatteryStatus.msg', 'VehicleCommandAck.msg'):
            path = self.root / 'install/share/px4_msgs/msg' / filename
            contents = path.read_bytes()
            path.unlink()
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                self.verify()
            with self.subTest(direct_build=filename), self.assertRaises(ValueError):
                schema.check_message_schemas(self.root / 'install/share/px4_msgs', schema.H743_PROFILE)
            path.write_bytes(contents)

    def test_rewritten_manifest_cannot_redefine_pins(self):
        for folder in ('firmware/msg/versioned', 'px4_msgs/msg', 'install/share/px4_msgs/msg'):
            path = self.root / folder / 'VehicleStatus.msg'
            path.write_bytes(path.read_bytes() + b'\nbool unexpected\n')
        path = self.root / 'schema.json'
        manifest = json.loads(path.read_text())
        manifest['schemas'] = schema.schema_hashes(self.root / 'px4_msgs')
        manifest['firmware_inputs'] = schema.firmware_inputs(self.root / 'firmware', schema.H743_PROFILE)
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'exact H743'):
            self.verify()

    def test_board_client_and_platform_changes(self):
        for relative in schema.H743_INPUTS:
            path = self.root / 'firmware' / relative
            contents = path.read_bytes()
            path.write_bytes(contents + b'\n# changed\n')
            with self.subTest(path=relative), self.assertRaisesRegex(ValueError, 'exact H743'):
                self.verify()
            path.write_bytes(contents)
        path = self.root / 'schema.json'
        manifest = json.loads(path.read_text())
        manifest['platform_contract']['px4_msgs_commit'] = '0' * 40
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'platform/message/transport'):
            self.verify()

    def test_required_dds_publications_and_versions(self):
        import yaml
        publications = yaml.safe_load((self.root / 'firmware' / schema.DDS_TOPICS).read_text())['publications']
        for topic in schema.required_publications(schema.H743_PROFILE, self.root / 'px4_msgs'):
            with self.subTest(topic=topic), self.assertRaises(ValueError):
                schema.validate_topics([p for p in publications if p['topic'] != topic],
                                       self.root / 'px4_msgs', schema.H743_PROFILE)
        path = self.root / 'px4_msgs/msg/VehicleCommandAck.msg'
        path.write_text(path.read_text().replace('MESSAGE_VERSION = 1', 'MESSAGE_VERSION = 2'))
        with self.assertRaisesRegex(ValueError, 'expected 1'):
            schema.validate_topics(publications, self.root / 'px4_msgs', schema.H743_PROFILE)
