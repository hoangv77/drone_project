import math
import unittest

from drone_vision.tracking import TagTrack


class TrackingTest(unittest.TestCase):
    pose = (0.1, -0.2, 1.0, 0.0, 0.0, 0.0, 1.0)
    stamp = 1_796_356_000_000_000_010

    def setUp(self):
        self.track = TagTrack(100, 10.0, 2.0)

    def test_only_identical_integer_stamp_joins_in_either_arrival_order(self):
        a = self.stamp
        self.track.transform(a - 1, a + 2, 10, self.pose)
        self.track.transform(a + 1, a + 2, 11, self.pose)
        self.track.observe(a, a + 2, 12, [(0, 12.0)])
        self.assertEqual(self.track.result(), (a, 'waiting_for_transform', 12.0, None))
        self.track.transform(a, a + 3, 13, self.pose)
        self.assertEqual(self.track.result(), (a, 'tracked', 12.0, self.pose))
        self.track.observe(a + 1, a + 4, 14, [(0, 12.0)])
        self.assertEqual(self.track.result(), (a + 1, 'tracked', 12.0, self.pose))

    def test_duplicate_transform_invalidates_and_blank_frame_clears_pose(self):
        a = self.stamp
        self.track.observe(a, a + 1, 10, [(0, 12.0)])
        self.track.transform(a, a + 2, 11, self.pose)
        self.track.transform(a, a + 3, 12, self.pose)
        self.assertEqual(self.track.result()[1::2], ('ambiguous_transform', None))
        self.track.observe(a + 1, a + 4, 13, ())
        self.track.observe(a + 1, a + 5, 14, [(0, 12.0)])
        self.assertEqual(self.track.result()[1::2], ('target_absent', None))
        self.track.observe(a + 2, a + 6, 15, [(0, 12.0)])
        self.track.transform(a + 2, a + 7, 16, self.pose)
        self.assertEqual(self.track.result()[1::2], ('tracked', self.pose))

    def test_pose_and_quality_bounds(self):
        for offset, (detections, pose, state) in enumerate((
                ([(0, 12.0), (0, 12.0)], self.pose, 'ambiguous_detection'),
                ([(1, 12.0)], self.pose, 'low_detection_quality'),
                ([(0, math.nan)], self.pose, 'low_detection_quality'),
                ([(0, 9.99)], self.pose, 'low_detection_quality'),
                ([(0, 12.0)], None, 'invalid_transform'),
                ([(0, 12.0)], (0, 0, -1, 0, 0, 0, 1), 'invalid_transform'),
                ([(0, 12.0)], (0, 0, 3, 0, 0, 0, 1), 'invalid_transform'),
                ([(0, 12.0)], (0, 0, 1, 0, 0, 0, 0), 'invalid_transform'),
                ([(0, 12.0)], (0, 0, 1, 0, 0, 0, math.inf), 'invalid_transform'))):
            with self.subTest(offset=offset):
                stamp = self.stamp + offset * 10
                self.track.observe(stamp, stamp + 2, 10, detections)
                self.track.transform(stamp, stamp + 3, 11, pose)
                self.assertEqual(self.track.result()[1::2], (state, None))

    def test_paused_clock_expires_and_seek_requires_a_new_process(self):
        a = self.stamp
        self.track.observe(a, a + 2, 10, [(0, 12.0)])
        self.track.transform(a, a + 3, 11, self.pose)
        self.track.update_time(a + 3, 108)
        self.assertEqual(self.track.result()[1::2], ('expired', None))
        self.track.observe(a, a + 3, 109, [(0, 12.0)])
        self.track.transform(a, a + 3, 109, self.pose)
        self.assertEqual(self.track.result()[1::2], ('expired', None))
        self.track.update_time(a - 1, 110)
        self.track.invalidate('source_unavailable')
        self.track.observe(a + 1, a + 2, 111, [(0, 12.0)])
        self.assertEqual(self.track.result()[1::2], ('clock_reset', None))

    def test_transform_cannot_outlive_its_steady_lease_before_detection(self):
        a = self.stamp
        self.track.transform(a, a + 3, 11, self.pose)
        self.track.observe(a, a + 3, 108, [(0, 12.0)])
        self.assertEqual(self.track.result()[1::2], ('expired', None))

    def test_expiry_preserves_fresh_newer_transform_for_reacquisition(self):
        a = self.stamp
        self.track.observe(a, a + 2, 10, [(0, 12.0)])
        self.track.transform(a, a + 3, 11, self.pose)
        self.track.transform(a + 4, a + 4, 105, self.pose)
        self.track.observe(a + 4, a + 5, 108, [(0, 12.0)])
        self.assertEqual(self.track.result(), (a + 4, 'tracked', 12.0, self.pose))

    def test_out_of_order_future_and_source_old_frames_do_not_refresh(self):
        a = self.stamp
        self.track.observe(a, a + 2, 10, [(0, 12.0)])
        self.track.transform(a, a + 3, 11, self.pose)
        self.track.observe(a - 1, a + 4, 12, ())
        self.track.observe(a + 10, a + 4, 12, ())
        self.track.observe(a + 1, a + 102, 12, ())
        self.assertEqual(self.track.result()[0::2], (a, None))
        self.assertEqual(self.track.result()[1], 'expired')
