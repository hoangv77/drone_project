"""ROS transport check with only normalized mock telemetry; no controller."""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipUnless(os.environ.get('CM5_TEST_ROS') == '1', 'requires sourced ROS overlay')
class HardwareDiagnosticsROSTests(unittest.TestCase):
    def test_observer_publishes_unknown_faults_loss_and_persistent_evidence(self):
        import json
        import rclpy
        from diagnostic_msgs.msg import DiagnosticArray
        from px4_interface_node.msg import DroneState
        from rclpy.qos import qos_profile_sensor_data
        from hardware_health import HealthObserver
        rclpy.init(args=[])
        self.addCleanup(rclpy.shutdown)
        observer_node = rclpy.create_node('hardware_diagnostics_observer_test')
        peer = rclpy.create_node('hardware_diagnostics_mock_peer')
        self.addCleanup(observer_node.destroy_node)
        self.addCleanup(peer.destroy_node)
        with tempfile.TemporaryDirectory() as directory:
            observer = HealthObserver(observer_node, {'evidence_directory': directory,
                'temperature_path': '/nonexistent/cm5-temperature', 'vcgencmd': '/nonexistent/vcgencmd'})
            self.addCleanup(observer.close)
            received = []
            peer.create_subscription(DiagnosticArray, '/diagnostics', received.append, 10)
            publisher = peer.create_publisher(DroneState, '/drone/state', qos_profile_sensor_data)
            def levels():
                return {item.name: int.from_bytes(item.level, byteorder="big") for item in received[-1].status}
            def cycle(message=None):
                if message is not None:
                    stamp = time.time_ns()
                    message.last_update_time.sec, message.last_update_time.nanosec = divmod(stamp, 1000000000)
                    publisher.publish(message)
                rclpy.spin_once(observer_node, timeout_sec=0.02)
                observer.tick()
                rclpy.spin_once(peer, timeout_sec=0.02)
            deadline = time.monotonic() + 5
            while not received and time.monotonic() < deadline:
                cycle()
            self.assertTrue(received)
            self.assertEqual(levels()['hardware/undervoltage'], 3)
            self.assertEqual(levels()['hardware/battery'], 3)
            message = DroneState()
            message.status_fresh = message.failsafe_flags_fresh = message.battery_fresh = True
            message.battery_remaining = 0.8
            message.pre_flight_checks_pass = True
            message.critical_failure = True
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                cycle(message)
                if levels()['hardware/sensor_fault'] == 2:
                    break
            self.assertEqual(levels()['hardware/sensor_fault'], 2)
            self.assertEqual(levels()['hardware/dds'], 0)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                cycle()
                if levels()['hardware/dds'] == 2:
                    break
            self.assertEqual(levels()['hardware/dds'], 2)
            self.assertEqual(levels()['hardware/battery'], 3)
            snapshot = json.loads((Path(directory) / 'latest.json').read_text())
            self.assertTrue(snapshot['statuses'])
            self.assertFalse(any(topic.startswith('/fmu/in/') and peer.count_publishers(topic)
                                 for topic, _ in peer.get_topic_names_and_types()))
