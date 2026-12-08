from types import SimpleNamespace
import unittest

from drone_vision.calibration import stamp_nanoseconds
from drone_vision.detection_contract import valid_observation, valid_targets


class DetectionContractTests(unittest.TestCase):
    def test_provenance_age_order_and_frame(self):
        valid = dict(stamp=10, now=11, max_age=5, frame='optical', optical='optical',
                     calibrated={10}, last_stamp=9, publishers=[('/', 'apriltag')])
        self.assertTrue(valid_observation(**valid))
        for change in (dict(now=16), dict(now=9), dict(last_stamp=10),
                       dict(frame='body'), dict(calibrated=set()),
                       dict(publishers=[('/', 'apriltag'), ('/', 'other')]),
                       dict(publishers=[('/', 'other')])):
            self.assertFalse(valid_observation(**(valid | change)))

    def test_adjacent_epoch_stamps_cannot_borrow_calibration(self):
        earlier, later = [stamp_nanoseconds(SimpleNamespace(sec=1_796_356_000, nanosec=offset))
                          for offset in (0, 1)]
        self.assertEqual(later - earlier, 1)
        valid = dict(stamp=later, now=later, max_age=500_000_000, frame='optical',
                     optical='optical', calibrated={later}, last_stamp=earlier,
                     publishers=[('/', 'apriltag')])
        self.assertTrue(valid_observation(**valid))
        self.assertFalse(valid_observation(**(valid | {'calibrated': {earlier}})))
        self.assertFalse(valid_observation(**(valid | {'last_stamp': later})))

    def test_tag_allowlist_and_duplicate(self):
        tag = SimpleNamespace(id=1, family='tag36h11')
        self.assertTrue(valid_targets([tag], {1}, '36h11'))
        self.assertFalse(valid_targets([tag, tag], {1}, '36h11'))
        self.assertFalse(valid_targets([tag], {2}, '36h11'))
        self.assertFalse(valid_targets([tag], {1}, '25h9'))
