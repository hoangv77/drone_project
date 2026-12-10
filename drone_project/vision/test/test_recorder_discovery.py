from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from drone_vision.recorder import bag_shutdown_error, wait_for_bag_topics


class RecorderDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.elapsed = 0.0
        clock = patch('drone_vision.recorder.time.monotonic', lambda: self.elapsed)
        clock.start()
        self.addCleanup(clock.stop)

    def spin(self, node, *, timeout_sec):
        self.elapsed += timeout_sec

    def count_publishers(self, topic):
        return int(topic == '/camera_info' and self.elapsed >= 3)

    def test_waits_for_discovery_after_two_seconds_and_returns_early(self):
        self.assertEqual(wait_for_bag_topics(
            self, ['/camera_info'], self.spin, lambda: False), ['/camera_info'])
        self.assertGreaterEqual(self.elapsed, 3)
        self.assertLess(self.elapsed, 5)

    def test_returns_only_available_topics_at_the_deadline(self):
        self.assertEqual(wait_for_bag_topics(
            self, ['/camera_info', '/missing'], self.spin, lambda: False), ['/camera_info'])
        self.assertAlmostEqual(self.elapsed, 5)

    def test_interruption_ends_discovery_before_deadline(self):
        self.assertEqual(wait_for_bag_topics(
            self, ['/camera_info'], self.spin, lambda: self.elapsed >= 1), [])
        self.assertLess(self.elapsed, 3)


class BagShutdownTests(unittest.TestCase):
    def test_empty_bag_cannot_report_a_successful_shutdown(self):
        with tempfile.TemporaryDirectory() as directory:
            bag = Path(directory)
            metadata = bag / 'metadata.yaml'
            self.assertIn('did not produce', bag_shutdown_error(bag))
            metadata.write_text('rosbag2_bagfile_information: {message_count: 0}')
            self.assertIn('no messages', bag_shutdown_error(bag))
            metadata.write_text('rosbag2_bagfile_information: {message_count: 2}')
            self.assertEqual(bag_shutdown_error(bag), '')

    def test_corrupt_metadata_or_message_count_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            bag = Path(directory)
            for payload in ('[', '{}', 'rosbag2_bagfile_information: {message_count: true}'):
                (bag / 'metadata.yaml').write_text(payload)
                self.assertIn('invalid', bag_shutdown_error(bag))
