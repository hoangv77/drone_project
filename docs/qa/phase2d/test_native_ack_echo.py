from pathlib import Path
import sys
from unittest import TestCase
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_ack_echo_probe import EchoSession, Request, ack_disposition


class NativeAckEchoTests(TestCase):
    def setUp(self):
        self.session = EchoSession(UUID(int=1))
        self.first = self.session.next_component()
        self.second = self.session.next_component()
        self.request = Request(self.second, 100, 1000, 2000)
        self.ack = dict(writer='expected', command=401, system=1, component=self.second,
                        external=False, steady_us=1500, source_us=130, wall_us=135, result=0)

    def test_native_address_space_is_session_scoped_and_never_reused(self):
        rest = [self.session.next_component() for _ in range(253)]
        self.assertEqual(len(set([self.first, self.second, *rest])), 255)
        with self.assertRaises(RuntimeError):
            self.session.next_component()
        other = EchoSession(UUID(int=2))
        self.assertNotEqual(self.first >> 8, other.next_component() >> 8)

    def test_old_same_command_native_address_never_matches_retry(self):
        old = dict(self.ack, component=self.first, source_us=134)
        self.assertEqual(ack_disposition(self.request, old, 'expected', 0), 'address_or_command_mismatch')
        self.assertEqual(ack_disposition(self.request, self.ack, 'expected', 0), 'accepted')

    def test_replay_and_future_stamp_cannot_override_other_gates(self):
        for overrides, reason in [
                ({'writer': None}, 'source_mismatch'),
                ({'system': 2}, 'address_or_command_mismatch'),
                ({'external': True}, 'address_or_command_mismatch'),
                ({'steady_us': 2000}, 'deadline'),
                ({'wall_us': 60000}, 'clock_discontinuity'),
                ({'source_us': 100}, 'timestamp_fence'),
                ({'source_us': 136}, 'timestamp_fence'),
                ({'result': 2}, 'nonaccepted_ack')]:
            self.assertEqual(ack_disposition(self.request, self.ack | overrides, 'expected', 0), reason)
        self.assertEqual(ack_disposition(self.request, self.ack, 'expected', 130), 'timestamp_fence')
