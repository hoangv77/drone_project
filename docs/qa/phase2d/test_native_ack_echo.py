import json
from pathlib import Path
import sys
from unittest import TestCase
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_ack_echo_probe import EchoSession, Request, ack_disposition, evaluate_window, loopback_only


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

    def test_historical_static_return_addresses_lack_a_native_transaction_echo(self):
        results = json.loads((Path(__file__).resolve().parents[1] /
                              'DEVELOPMENT_PREFLIGHT_RESULTS.json').read_text())
        campaigns = [*results['campaigns'].values(),
                     *results['remediation_2026_12_10']['campaigns'].values(),
                     results['clock_ack_follow_up_2026_12_10']]
        rows = [row for campaign in campaigns for row in campaign['adapter_ack_rejections']
                if int(row['command']) == self.ack['command']]
        self.assertGreaterEqual(len(rows), 9)
        for row in rows:
            system, component = map(int, row['target'].split('/'))
            wire = self.ack | dict(system=system, component=component, source_us=int(row['stamp']))
            self.assertEqual(ack_disposition(self.request, wire, 'expected', 0), 'address_or_command_mismatch')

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

    def test_duplicate_missing_and_reordered_echo_windows(self):
        old = self.ack | dict(component=self.first)
        for acks, expected in [([], None), ([old], None), ([self.ack, self.ack], None),
                               ([self.ack, old], self.ack), ([old, self.ack], self.ack)]:
            self.assertEqual(evaluate_window(self.request, acks, 'expected', 0)[2], expected)

    def test_only_loopback_and_disabled_default_tunnels_allowed(self):
        self.assertTrue(loopback_only({'lo', 'sit0'}, {'sit0': 0x80}.__getitem__))
        self.assertFalse(loopback_only({'lo', 'sit0'}, {'sit0': 0x81}.__getitem__))
        self.assertFalse(loopback_only({'lo', 'eth0'}, {'eth0': 0}.__getitem__))
        self.assertFalse(loopback_only({'sit0'}, {'sit0': 0}.__getitem__))

    def test_distinct_session_uuids_can_alias_finite_wire_identity(self):
        first = EchoSession(UUID(int=1)).next_component()
        alias = EchoSession(UUID(int=64)).next_component()
        self.assertEqual(first, alias)
        # UUID is evidence-local; the wire matcher cannot distinguish these.
        request = Request(first, 100, 1000, 2000)
        self.assertEqual(ack_disposition(request, self.ack | dict(component=alias), 'expected', 0), 'accepted')
        # This is a documented diagnostic limitation, never operational proof.

    def test_contradictory_duplicate_result_cannot_confirm_echo(self):
        contradictory = self.ack | dict(result=2)
        for responses in ([self.ack, contradictory], [contradictory, self.ack]):
            self.assertIsNone(evaluate_window(self.request, responses, 'expected', 0)[2])
