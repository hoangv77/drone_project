import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from probe_clock import summarize


class ClockTests(unittest.TestCase):
    def samples(self, offsets):
        previous = 0; result = []
        for i, offset in enumerate(offsets, 1):
            result.append(dict(monotonic_ns=i*50000000, wall_ns=1000000000+i*50000000+offset,
                               wall_minus_steady_step_s=(offset-previous)/1e9))
            previous = offset
        return result

    def test_steady_and_empty(self):
        self.assertTrue(summarize(self.samples([0, 1000, -1000]), 0, 1000000000, 60)['passed'])
        self.assertFalse(summarize([], 0, 1000000000, 60)['passed'])

    def test_pulse_and_accumulated_drift_fail(self):
        for offsets in ([0, 6400000000, 0], [0, 30000000, 60000000]):
            self.assertFalse(summarize(self.samples(offsets), 0, 1000000000, 60)['passed'])

    def test_sampling_gap_cannot_validate_clock(self):
        samples = self.samples([0, 0]); samples[1]['monotonic_ns'] += 500000000
        samples[1]['wall_ns'] += 500000000
        self.assertFalse(summarize(samples, 0, 1000000000, 60)['passed'])

    def test_raw_clock_step_cannot_be_hidden_by_serialized_step_field(self):
        samples = self.samples([30_000_000, -30_000_000, 0])
        for sample in samples:
            sample['wall_minus_steady_step_s'] = 0
        report = summarize(samples, 0, 1000000000, 60)
        self.assertFalse(report['passed'])
        self.assertAlmostEqual(report['maximum_absolute_step_s'], .06)

    def test_nonfinite_and_noninteger_clock_samples_fail_closed(self):
        for value in (float('nan'), float('inf'), 50_000_000.5, True):
            samples = self.samples([0, 0])
            samples[0]['monotonic_ns'] = value
            self.assertFalse(summarize(samples, 0, 1000000000, 60)['passed'])

    def test_recorded_integer_anchors_support_exact_replay(self):
        report = summarize(self.samples([0, 1000, -1000]), 0, 1000000000, 60)
        replay = summarize(report['samples'], report['start_monotonic_ns'], report['start_wall_ns'], report['duration_s'])
        self.assertEqual(replay, report)
