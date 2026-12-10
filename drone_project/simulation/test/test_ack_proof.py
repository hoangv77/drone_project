from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ack_proof import Ack, Request, correlate
from measure_native_clock import clock_interval


class AckProofTests(unittest.TestCase):
    def setUp(self):
        self.request = Request('session', 12, 401, (1, 191), 'writer', 100, 10, 20)
        self.ack = Ack('session', 12, 401, (1, 191), 'writer', False, 104, 108, 16, (103, 105))

    def test_only_unique_ack_with_independent_token_and_event_interval_correlates(self):
        self.assertIs(correlate(self.request, [self.ack]), self.ack)
        for change in ({'native_token': None}, {'native_token': 11},
                       {'generation_wall_interval_us': None},
                       {'generation_wall_interval_us': (100, 106)},
                       {'generation_wall_interval_us': (103, 109)}):
            self.assertIsNone(correlate(self.request, [replace(self.ack, **change)]))

    def test_missing_duplicate_delayed_and_reordered_acks(self):
        self.assertIsNone(correlate(self.request, []))
        self.assertIsNone(correlate(self.request, [self.ack, self.ack]))
        late = replace(self.ack, receipt_steady_us=20)
        earlier = replace(self.ack, native_token=11)
        self.assertIsNone(correlate(self.request, [late, earlier]))
        self.assertIs(correlate(self.request, [self.ack, earlier]), self.ack)
        self.assertIsNone(correlate(replace(self.request, last_ack_us=104), [self.ack]))

    def test_source_session_and_original_time_fences_still_apply(self):
        for change in ({'source_us': 109}, {'source_us': 100}, {'address': (1, 192)},
                       {'session': 'previous'}, {'writer': 'other'}, {'external': True},
                       {'receipt_steady_us': 9}):
            self.assertIsNone(correlate(self.request, [replace(self.ack, **change)]))


class NativeClockIntervalTests(unittest.TestCase):
    output = '''timestamp: 900000 (0.100000 seconds ago)
source_protocol: 2
remote_timestamp: 2000000
observed_offset: -1000000
estimated_offset: -1000040
round_trip_time: 0
'''

    def test_pointwise_bound_retains_nonzero_uncertainty_even_with_zero_dds_rtt(self):
        row = clock_interval(self.output, 2_000_000_000, 2_002_000_000, 5, 2_000_005)
        self.assertEqual(row['offset_interval_us'], [999998, 1002002])
        self.assertEqual(row['estimate_error_interval_us'], [-1962, 42])

    def test_missing_stale_foreign_or_discontinuous_sample_is_unusable(self):
        for output in ('', self.output.replace('0.100000', '2.100000'),
                       self.output.replace('source_protocol: 2', 'source_protocol: 1')):
            with self.assertRaises(ValueError):
                clock_interval(output, 2_000_000_000, 2_002_000_000, 5, 2_000_005)
        with self.assertRaises(ValueError):
            clock_interval(self.output, 2_000_000_000, 2_203_000_000, 5, 2_000_005)
