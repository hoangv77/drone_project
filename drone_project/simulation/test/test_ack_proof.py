from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ack_proof import Ack, Request, correlate
from measure_native_clock import clock_interval


class AckProofTests(unittest.TestCase):
    def setUp(self):
        self.request = Request('session', 12, 401, (1, 191), 'writer', 100, 10, 20, 100)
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

    def test_wall_steady_discontinuity_cannot_prove_an_ack(self):
        # Identity, source fence and event interval still fit after a wall step.
        for delta in (-50_001, 50_001):
            request = replace(self.request, fence_us=100_000, dispatch_wall_us=100_000,
                              deadline_steady_us=200_000)
            ack = replace(self.ack, source_us=100_004, receipt_us=200_006+delta,
                          receipt_steady_us=100_016,
                          generation_wall_interval_us=(100_003, 100_005))
            self.assertIsNone(correlate(request, [ack]))

    def test_malformed_request_or_event_interval_is_not_proof(self):
        for request in (replace(self.request, token=-1),
                        replace(self.request, deadline_steady_us=10)):
            self.assertIsNone(correlate(request, [self.ack]))
        for interval in ((103,), (103, 105, 106), (103, float('inf'))):
            self.assertIsNone(correlate(self.request, [replace(
                self.ack, generation_wall_interval_us=interval)]))

    def test_dispatch_clock_is_independent_of_source_watermark(self):
        request = replace(self.request, fence_us=60_100)
        ack = replace(self.ack, source_us=60_104, receipt_us=60_108,
                      generation_wall_interval_us=(60_103, 60_105))
        self.assertIsNone(correlate(request, [ack]))

    def test_numeric_fields_reject_strings_floats_booleans_and_nonfinite(self):
        for record, fields in ((self.request, ('token', 'command', 'fence_us', 'dispatch_wall_us',
                                              'dispatch_steady_us', 'deadline_steady_us', 'last_ack_us')),
                               (self.ack, ('native_token', 'command', 'source_us', 'receipt_us',
                                          'receipt_steady_us'))):
            for field in fields:
                for value in ('104', 104.5, True, float('nan'), float('inf'), None):
                    with self.subTest(record=type(record).__name__, field=field, value=value):
                        changed = replace(record, **{field: value})
                        request, ack = (changed, self.ack) if isinstance(record, Request) else (self.request, changed)
                        self.assertIsNone(correlate(request, [ack]))
        for address in ((True, 191), (1.0, 191), [1, 191], (1,), (0, 191)):
            self.assertIsNone(correlate(replace(self.request, address=address), [self.ack]))
            self.assertIsNone(correlate(self.request, [replace(self.ack, address=address)]))
        self.assertIsNone(correlate(self.request, [replace(self.ack, external=0)]))
        self.assertIsNone(correlate(self.request, [None]))
        self.assertIsNone(correlate(self.request, None))

    def test_matching_duplicate_cannot_be_filtered_into_unique_proof(self):
        for change in ({'generation_wall_interval_us': (105, 103)},
                       {'generation_wall_interval_us': None}, {'source_us': 100},
                       {'receipt_steady_us': 20}, {'external': True}):
            duplicate = replace(self.ack, **change)
            for window in ([duplicate, self.ack], [self.ack, duplicate]):
                with self.subTest(change=change):
                    self.assertIsNone(correlate(self.request, window))

    def test_session_and_writer_replacement_and_same_command_replay(self):
        old = self.ack
        request = replace(self.request, session='replacement', writer='new-writer')
        self.assertIsNone(correlate(request, [old]))
        current = replace(self.ack, session=request.session, writer=request.writer)
        self.assertIs(correlate(request, [old, current]), current)
        # Same-command repetition needs independent native identity, not local IDs.
        self.assertIsNone(correlate(replace(self.request, token=13), [old]))

    def test_exact_clock_step_limit_and_one_microsecond_over(self):
        for delta, accepted in ((-50000, True), (50000, True), (-50001, False), (50001, False)):
            request = replace(self.request, fence_us=100000, dispatch_wall_us=100000,
                              deadline_steady_us=200000)
            ack = replace(self.ack, source_us=100004, receipt_us=200006+delta,
                          receipt_steady_us=100016, generation_wall_interval_us=(100003, 100005))
            self.assertEqual(correlate(request, [ack]) is ack, accepted)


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

    def test_malformed_ambiguous_listener_samples_and_fields_rejected(self):
        for output in (self.output+self.output,
                       self.output+'estimated_offset: -1000041\n',
                       self.output.replace('estimated_offset: -1000040', 'estimated_offset: -1000040.5'),
                       self.output.replace('round_trip_time: 0', 'round_trip_time: -1'),
                       self.output.replace('0.100000', '0.1000000'),
                       self.output.replace('timestamp: 900000', 'timestamp: 0')):
            with self.subTest(output=output), self.assertRaises(ValueError):
                clock_interval(output, 2000000000, 2002000000, 5, 2000005)

    def test_clock_brackets_must_be_integer_and_forward(self):
        clocks = (2000000000, 2002000000, 5, 2000005)
        for index in range(4):
            for value in (True, -1, '2000', float('nan'), float('inf'), 1.5):
                changed = list(clocks); changed[index] = value
                with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                    clock_interval(self.output, *changed)
        for changed in ((2000000000, 1999999999, 5, 2000005), (2000000000, 2000000000, 5, 5)):
            with self.assertRaises(ValueError):
                clock_interval(self.output, *changed)

    def test_pointwise_intervals_do_not_establish_cross_event_mapping(self):
        first = clock_interval(self.output, 2000000000, 2002000000, 5, 2000005)
        later = clock_interval(self.output, 2100000000, 2102000000, 100000005, 102000005)
        self.assertEqual(first['mapping_scope'], 'pointwise_listener_read_only')
        self.assertEqual(first['query_elapsed_ns'], 2000000)
        self.assertLess(first['offset_interval_us'][1], later['offset_interval_us'][0])
