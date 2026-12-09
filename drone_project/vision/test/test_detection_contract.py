from types import SimpleNamespace
import unittest

from drone_vision.calibration import stamp_nanoseconds
from drone_vision.detection_contract import valid_observation, valid_targets


class DetectionContractTests(unittest.TestCase):
    def test_provenance_age_order_and_frame(self):
        valid = dict(stamp=10, now=10.1, max_age=0.5, frame='optical', optical='optical',
                     calibrated={10}, last_stamp=9, publishers=[('/', 'apriltag')])
        self.assertTrue(valid_observation(**valid))
        for change in (dict(now=11), dict(now=9), dict(last_stamp=10),
                       dict(frame='body'), dict(calibrated=set()),
                       dict(publishers=[('/', 'apriltag'), ('/', 'other')]),
                       dict(publishers=[('/', 'other')])):
            self.assertFalse(valid_observation(**(valid | change)))

    def test_adjacent_epoch_stamps_keep_distinct_identity(self):
        older = stamp_nanoseconds(SimpleNamespace(sec=1_800_000_000, nanosec=123))
        newer = stamp_nanoseconds(SimpleNamespace(sec=1_800_000_000, nanosec=124))
        self.assertEqual(newer - older, 1)
        args = (newer, 1, 'optical', 'optical', {newer}, older, [('/', 'apriltag')])
        self.assertTrue(valid_observation(newer, *args))
        self.assertFalse(valid_observation(older, *args))
        self.assertFalse(valid_observation(newer, newer + 2, *args[1:]))

    def test_noncanonical_stamps_cannot_alias_a_valid_stamp(self):
        for sec, nanosec in ((3, 1_000_000_001), (5, -999_999_999), (-1, 1)):
            self.assertEqual(stamp_nanoseconds(SimpleNamespace(sec=sec, nanosec=nanosec)), 0)

    def test_tag_allowlist_and_duplicate(self):
        tag = SimpleNamespace(id=1, family='tag36h11')
        self.assertTrue(valid_targets([tag], {1}, '36h11'))
        self.assertFalse(valid_targets([tag, tag], {1}, '36h11'))
        self.assertFalse(valid_targets([tag], {2}, '36h11'))
        self.assertFalse(valid_targets([tag], {1}, '25h9'))
