"""Opt-in AprilTag observation node with no mission or flight endpoints."""
import math
import time

from apriltag_msgs.msg import AprilTagDetectionArray
from builtin_interfaces.msg import Time
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
import rclpy
from rclpy.clock import Clock, ClockType, JumpThreshold
from rclpy.duration import Duration
from rclpy.node import Node
from std_msgs.msg import Header
from tf2_msgs.msg import TFMessage

from .calibration import stamp_nanoseconds
from .tracking import TagTrack

DETECTIONS = '/vision/validated_detections'
TRANSFORMS = '/vision/tag_tf'


class TagTracker(Node):
    def __init__(self):
        super().__init__('tag_tracker')
        self.optical = self.declare_parameter('optical_frame', 'camera_optical_frame').value
        self.family = self.declare_parameter('tag_family', '36h11').value.removeprefix('tag')
        self.tag_id = self.declare_parameter('tag_id', -1).value
        self.child = self.declare_parameter('tag_frame', '').value or f'tag{self.family}:{self.tag_id}'
        self.size = self.declare_parameter('tag_size_m', 0.0).value
        self.max_range = self.declare_parameter('max_range_m', 0.0).value
        max_age = self.declare_parameter('max_age_s', 0.5).value
        margin = self.declare_parameter('min_decision_margin', 0.0).value
        if (self.tag_id < 0 or not self.family or not self.optical or self.child == self.optical
                or not all(math.isfinite(x) and x > 0 for x in (self.size, max_age))):
            raise ValueError('Set tag_id, tag_size_m and distinct frame names')
        self.track = TagTrack(round(max_age * 1_000_000_000), margin, self.max_range)
        self.authorities = None
        self.last_report = None
        self.output = self.create_publisher(DiagnosticArray, '/vision/tag_track', 10)
        self.create_subscription(AprilTagDetectionArray, DETECTIONS, self.detected, 10)
        self.create_subscription(TFMessage, TRANSFORMS, self.transformed, 100)
        self.jump = self.get_clock().create_jump_callback(
            JumpThreshold(min_forward=None, min_backward=Duration(nanoseconds=-1),
                          on_clock_change=True), post_callback=self.reset_clock)
        self.create_timer(0.05, self.refresh, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def authority(self, topic, node):
        endpoints = self.get_publishers_info_by_topic(topic)
        if len(endpoints) == 1:
            endpoint = endpoints[0]
            if (endpoint.node_namespace, endpoint.node_name) == ('/', node):
                return bytes(endpoint.endpoint_gid)
        return None

    def check_sources(self):
        sources = (self.authority(DETECTIONS, 'camera_gate'),
                   self.authority(TRANSFORMS, 'apriltag'))
        if None in sources or (self.authorities is not None and sources != self.authorities):
            self.track.invalidate('source_unavailable')
        self.authorities = sources
        return sources

    def clocks(self):
        return self.get_clock().now().nanoseconds, time.monotonic_ns()

    def reset_clock(self, _):
        self.track.invalidate('clock_reset')

    def refresh(self):
        self.check_sources()
        self.track.update_time(*self.clocks())
        self.report()

    def detected(self, array):
        camera, detector = self.check_sources()
        if None in (camera, detector):
            return
        stamp = stamp_nanoseconds(array.header.stamp)
        if array.header.frame_id != self.optical:
            self.track.invalidate('wrong_frame')
        else:
            matches = [(tag.hamming, tag.decision_margin) for tag in array.detections
                       if tag.id == self.tag_id and tag.family.removeprefix('tag') == self.family]
            self.track.observe(stamp, *self.clocks(), matches)
        self.report()

    def transformed(self, message):
        transforms = [tf for tf in message.transforms if tf.child_frame_id == self.child]
        if not transforms:
            return
        camera, detector = self.check_sources()
        if None in (camera, detector):
            return
        now, steady = self.clocks()
        for tf in transforms:
            stamp = stamp_nanoseconds(tf.header.stamp)
            pose = None
            if tf.header.frame_id == self.optical:
                t, q = tf.transform.translation, tf.transform.rotation
                pose = (t.x, t.y, t.z, q.x, q.y, q.z, q.w)
            self.track.transform(stamp, now, steady, pose)
        self.report()

    def report(self):
        result = self.track.result()
        if result == self.last_report:
            return
        self.last_report = result
        stamp, state, margin, pose = result
        fields = {'family': self.family, 'id': self.tag_id, 'child_frame': self.child,
                  'configured_tag_size_m': self.size, 'uncertainty': 'unmeasured'}
        if margin is not None:
            fields['decision_margin'] = margin
        if pose is not None:
            fields.update(zip(('x_m', 'y_m', 'z_m', 'qx', 'qy', 'qz', 'qw'), pose))
        status = DiagnosticStatus(
            name='drone_vision/tag_tracker', hardware_id=self.child, message=state,
            level=DiagnosticStatus.OK if pose is not None else DiagnosticStatus.WARN,
            values=[KeyValue(key=key, value=str(value)) for key, value in fields.items()])
        sec, nanosec = divmod(stamp, 1_000_000_000)
        self.output.publish(DiagnosticArray(
            header=Header(stamp=Time(sec=sec, nanosec=nanosec), frame_id=self.optical),
            status=[status]))


def main():
    rclpy.init()
    try:
        node = TagTracker()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
    finally:
        rclpy.try_shutdown()
