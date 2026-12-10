import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
from mission_observer import MissionObserver

try:
    from pymavlink.dialects.v20 import common
except ImportError:
    common = None


class MissionObserverTests(unittest.TestCase):
    def setUp(self):
        self.observer = MissionObserver('sitl-session', 1, 1, max_age=2, mission_timeout=5)
        self.index = 0

    def send(self, kind, at, *, wire_seq=None, session='sitl-session', system=1, component=1,
             received=None, **fields):
        index = self.index
        self.index += 1
        frame = SimpleNamespace(get_type=lambda: kind, get_seq=lambda: index % 256 if wire_seq is None else wire_seq,
                                get_srcSystem=lambda: system, get_srcComponent=lambda: component, **fields)
        return self.observer.observe(frame, session=session, index=index,
                                     received_s=at if received is None else received, now=at)

    def current(self, at, seq=0, mission_id=9, total=3, state=3, mission_mode=1):
        return self.send('MISSION_CURRENT', at, seq=seq, mission_id=mission_id,
                         total=total, mission_state=state, mission_mode=mission_mode)

    def mode(self, at, mode, armed=True):
        return self.send('HEARTBEAT', at, autopilot=12, base_mode=129 if armed else 1,
                         custom_mode=(mode << 24) | (4 << 16))

    def test_waypoint_progress_requires_explicit_native_completion(self):
        self.mode(0, 4)
        self.current(.1)
        self.current(.2, 1)
        self.assertEqual(self.observer.snapshot(.2)['progression'], 'advance')
        self.current(.3, 3)
        self.send('MISSION_ITEM_REACHED', .4, seq=3)
        row = self.observer.snapshot(.4)
        self.assertEqual((row['seq'], row['progression'], row['unbound_reached_seq']), (3, 'jump', 3))
        self.assertEqual(row['mission_status'], 'active')
        self.current(.5, 2)
        self.assertEqual(self.observer.snapshot(.5)['progression'], 'backward')
        self.current(.6, 3, state=5)
        self.assertEqual(self.observer.snapshot(.6)['mission_status'], 'complete')

    def test_mode_loss_cannot_confirm_active_route(self):
        self.mode(0, 4)
        self.current(1)
        self.current(2)
        self.assertEqual(self.observer.snapshot(2)['mission_status'], 'mode_unconfirmed')
        self.assertEqual(self.observer.snapshot(4)['mission_status'], 'observation_lost')

    def test_pause_and_resume_require_coherent_vehicle_and_mission_mode(self):
        self.mode(0, 4)
        self.current(.1, state=4, mission_mode=2)
        self.assertEqual(self.observer.snapshot(.1)['mission_status'], 'mode_unconfirmed')
        self.mode(.2, 3)
        self.assertEqual(self.observer.snapshot(.2)['mission_status'], 'paused')
        self.mode(.3, 4)
        self.current(.4, 1, state=3)
        self.assertEqual(self.observer.snapshot(.4)['mission_status'], 'active')

    def test_timeout_cannot_be_rescued_by_late_completion(self):
        self.current(0)
        self.current(4)
        self.assertEqual(self.observer.snapshot(5)['mission_status'], 'timed_out')
        self.current(5.1, 3, state=5)
        self.assertEqual(self.observer.snapshot(5.1)['mission_status'], 'timed_out')
        self.current(5.2, mission_id=10)
        self.assertEqual(self.observer.snapshot(5.2)['plan_id'], 10)

    def test_unknown_legacy_fields_and_inconsistent_count(self):
        self.send('MISSION_CURRENT', 0, seq=1)
        self.assertIsNone(self.observer.snapshot(0)['plan_id'])
        self.current(.1)
        self.current(.2, 2, total=4, state=5)
        self.current(.3, 2, total=4, state=5)
        self.assertEqual(self.observer.snapshot(.3)['mission_status'], 'unknown')

    def test_reordered_delayed_and_foreign_messages_cannot_renew_evidence(self):
        self.current(0)
        for wrong in ({'system': 2}, {'component': 42}, {'session': 'restart'}):
            self.assertEqual(self.send('MISSION_CURRENT', .2, **wrong), 'source_mismatch')
        for wire_seq in (0, 255):
            self.assertEqual(self.send('MISSION_CURRENT', .3, wire_seq=wire_seq), 'duplicate_or_reordered_packet')
        self.assertEqual(self.send('MISSION_CURRENT', 2.1, received=.1), 'stale_or_reordered')
        self.assertEqual(self.observer.snapshot(2.1)['mission_status'], 'observation_lost')

    def test_reconnection_does_not_inherit_completion_or_ground_state(self):
        self.current(0, state=5)
        self.mode(.1, 6, armed=False)
        self.send('EXTENDED_SYS_STATE', .2, landed_state=1)
        self.assertTrue(self.observer.snapshot(.2)['landed_disarmed_observed'])
        self.assertEqual(self.send('HEARTBEAT', 3, session='reconnected'), 'source_mismatch')
        self.assertEqual(self.observer.snapshot(3)['mission_status'], 'observation_lost')
        self.observer = MissionObserver('reconnected', 1, 1, max_age=2, mission_timeout=5)
        self.assertEqual(self.send('MISSION_CURRENT', 3.1), 'source_mismatch')
        row = self.observer.snapshot(3.1)
        self.assertIsNone(row['plan_id'])
        self.assertFalse(row['landed_disarmed_observed'])

    def test_packet_wrap_and_capture_gap(self):
        self.index = 254
        self.mode(0, 4)
        self.current(.1)
        self.current(.2, 1)
        self.assertEqual(self.observer.snapshot(.2)['progression'], 'advance')
        self.index += 1
        self.current(.3, 2)
        row = self.observer.snapshot(.3)
        self.assertEqual((row['mission_status'], row['progression']), ('mode_unconfirmed', 'first'))

    def test_rtl_and_landing_require_distinct_fresh_ground_evidence(self):
        self.mode(0, 5)
        self.assertEqual(self.observer.snapshot(0)['return_cause'], 'unknown')
        self.send('EXTENDED_SYS_STATE', .1, landed_state=1)
        self.mode(.2, 6)
        self.mode(.3, 6, armed=False)
        row = self.observer.snapshot(.3)
        self.assertTrue(row['landing_mode_observed'])
        self.assertFalse(row['landed_disarmed_observed'])
        self.assertNotEqual(row['mission_status'], 'complete')
        self.send('EXTENDED_SYS_STATE', .4, landed_state=1)
        self.assertTrue(self.observer.snapshot(.4)['landed_disarmed_observed'])
        self.assertFalse(self.observer.snapshot(2.4)['landed_disarmed_observed'])

    def test_plan_replacement_clears_previous_reach_and_landing_epoch(self):
        self.current(0)
        self.send('MISSION_ITEM_REACHED', .1, seq=1)
        self.mode(.2, 6, armed=False)
        self.send('EXTENDED_SYS_STATE', .3, landed_state=1)
        self.current(.4, mission_id=10)
        self.mode(.5, 6, armed=False)
        row = self.observer.snapshot(.5)
        self.assertEqual(row['plan_id'], 10)
        self.assertIsNone(row['unbound_reached_seq'])
        self.assertFalse(row['landed_disarmed_observed'])

    @unittest.skipIf(common is None, 'pinned pymavlink wheel unavailable')
    def test_read_only_cli_decodes_mavlink_bytes_and_rejects_bad_crc(self):
        link = common.MAVLink(None, srcSystem=1, srcComponent=1)
        context = common.MAVLink_mission_current_message(2, 3, 5, 2)
        frame = bytearray(context.pack(link)[:-2])
        # Encode the additional mission_id field from the pinned PX4 common
        # definition. Use a one-byte ID to exercise MAVLink 2 tail truncation.
        frame.append(42)
        frame[1] += 1
        crc = common.x25crc(frame[1:] + bytes([context.crc_extra])).crc
        frame.extend(crc.to_bytes(2, 'little'))
        with tempfile.TemporaryDirectory() as folder:
            capture = Path(folder) / 'capture.jsonl'
            command = [sys.executable, str(TOOLS / 'mission_observer.py'), str(capture),
                       '--session', 'sitl-session', '--system', '1', '--component', '1',
                       '--max-age', '2', '--mission-timeout', '5', '--end-at', '3']
            row = dict(session='sitl-session', index=0, received_s=0, frame_hex=frame.hex())
            capture.write_text(json.dumps(row) + '\n')
            result = subprocess.run(command, text=True, capture_output=True, check=True)
            observations = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual((observations[0]['plan_id'], observations[0]['mission_status']), (42, 'complete'))
            self.assertEqual(observations[1]['mission_status'], 'observation_lost')
            row['frame_hex'] = context.pack(link, force_mavlink1=True).hex()
            capture.write_text(json.dumps(row) + '\n')
            legacy = subprocess.run(command, text=True, capture_output=True, check=True)
            self.assertIsNone(json.loads(legacy.stdout.splitlines()[0])['plan_id'])
            row['frame_hex'] = (frame[:-1] + bytes([frame[-1] ^ 1])).hex()
            capture.write_text(json.dumps(row) + '\n')
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('CRC', result.stderr)
