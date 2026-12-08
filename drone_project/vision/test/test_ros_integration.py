"""Opt-in tests using the installed Humble package in an isolated domain."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest


@contextmanager
def process(command, **kwargs):
    proc = subprocess.Popen(command, start_new_session=True, **kwargs)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)


@unittest.skipUnless(os.environ.get('PHASE8_TEST_ROS') == '1', 'requires installed Humble vision overlay')
class IntegrationTest(unittest.TestCase):
    def setUp(self):
        import rclpy
        from ament_index_python.packages import get_package_prefix

        self.camera = Path(get_package_prefix('drone_vision')) / 'lib/drone_vision/test_camera'
        os.environ.update(ROS_LOCALHOST_ONLY='1', ROS_DOMAIN_ID='91')
        rclpy.init(args=[])
        self.addCleanup(rclpy.try_shutdown)
        self.node = rclpy.create_node('phase8_integration_test')
        self.addCleanup(self.node.destroy_node)

    def until(self, predicate, timeout=10):
        import rclpy
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)
            if predicate():
                return
        self.fail('Timed out waiting for expected ROS result')

    def test_camera_calibration_detection_and_disconnect(self):
        from apriltag_msgs.msg import AprilTagDetectionArray
        from ament_index_python.packages import get_package_share_directory
        from diagnostic_msgs.msg import DiagnosticArray
        from tf2_msgs.msg import TFMessage

        detections, diagnostics, transforms = [], [], []
        self.node.create_subscription(AprilTagDetectionArray, '/vision/detections', detections.append, 10)
        self.node.create_subscription(DiagnosticArray, '/diagnostics', diagnostics.append, 10)
        self.node.create_subscription(TFMessage, '/tf', transforms.append, 10)

        def diagnostic(text):
            return bool(diagnostics and text in diagnostics[-1].status[0].message)

        tag_config = Path(get_package_share_directory('drone_vision')) / 'config/apriltag.yaml'
        with process(['ros2', 'launch', 'drone_vision', 'vision.launch.py', f'tag_config:={tag_config}']):
            self.until(lambda: diagnostic('Camera stream unavailable'))
            for scenario, expected in [
                ('missing_info', 'Missing synchronized'), ('wrong_resolution', 'resolution differs'),
                ('stale', 'Stale or future-dated'), ('two_tags', {0, 1}), ('blank', set()),
            ]:
                detections.clear()
                diagnostics.clear()
                with process([self.camera, '--ros-args',
                              '-p', f'scenario:={scenario}']):
                    if isinstance(expected, str):
                        self.until(lambda: diagnostic(expected))
                        self.assertFalse(detections)
                    else:
                        self.until(lambda: any({d.id for d in frame.detections} == expected
                                               for frame in detections))
                        self.assertEqual(detections[-1].header.frame_id, 'camera_optical_frame')
                        if expected:
                            self.until(lambda: any(
                                {tf.child_frame_id for tf in msg.transforms
                                 if tf.header.frame_id == 'camera_optical_frame'
                                 and any(tf.header.stamp == frame.header.stamp for frame in detections)}
                                == {'tag36h11:0', 'tag36h11:1'} for msg in transforms))
                        self.until(lambda: diagnostic('Body-to-optical transform unavailable'))
                self.until(lambda: diagnostic('Camera stream unavailable'))

    def test_validated_stream_requires_measurement_time_transform(self):
        from ament_index_python.packages import get_package_share_directory
        from apriltag_msgs.msg import AprilTagDetectionArray
        from geometry_msgs.msg import TransformStamped
        from tf2_ros import StaticTransformBroadcaster
        import yaml

        raw, validated = [], []
        self.node.create_subscription(AprilTagDetectionArray, '/vision/detections', raw.append, 10)
        self.node.create_subscription(AprilTagDetectionArray, '/vision/validated_detections', validated.append, 10)
        share = Path(get_package_share_directory('drone_vision'))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'camera.yaml'
            config = yaml.safe_load((share / 'config/camera.yaml').read_text())
            config['camera_gate']['ros__parameters']['validated_tag_ids'] = [0, 1]
            path.write_text(yaml.safe_dump(config))
            with process(['ros2', 'launch', 'drone_vision', 'vision.launch.py',
                          f'camera_config:={path}', f'tag_config:={share / "config/apriltag.yaml"}']), \
                    process([self.camera]):
                self.until(lambda: len(raw) >= 3)
                self.assertFalse(validated)
                broadcaster = StaticTransformBroadcaster(self.node)
                transform = TransformStamped()
                transform.header.stamp = self.node.get_clock().now().to_msg()
                transform.header.frame_id = 'base_link'
                transform.child_frame_id = 'camera_optical_frame'
                transform.transform.rotation.w = 1.0
                broadcaster.sendTransform(transform)
                self.until(lambda: bool(validated))
                self.assertEqual({tag.id for tag in validated[-1].detections}, {0, 1})

    def test_standalone_tracker_joins_detector_tf_and_expires(self):
        from ament_index_python.packages import get_package_share_directory
        from apriltag_msgs.msg import AprilTagDetectionArray
        from diagnostic_msgs.msg import DiagnosticArray
        from geometry_msgs.msg import TransformStamped
        from tf2_msgs.msg import TFMessage
        from tf2_ros import StaticTransformBroadcaster
        import yaml

        reports, detections, transforms = [], [], []
        self.node.create_subscription(DiagnosticArray, '/vision/tag_track', reports.append, 10)
        self.node.create_subscription(AprilTagDetectionArray, '/vision/validated_detections',
                                      detections.append, 10)
        self.node.create_subscription(TFMessage, '/vision/tag_tf', transforms.append, 100)
        share = Path(get_package_share_directory('drone_vision'))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'camera.yaml'
            config = yaml.safe_load((share / 'config/camera.yaml').read_text())
            config['camera_gate']['ros__parameters']['validated_tag_ids'] = [0, 1]
            path.write_text(yaml.safe_dump(config))
            broadcaster = StaticTransformBroadcaster(self.node)
            transform = TransformStamped()
            transform.header.frame_id = 'base_link'
            transform.child_frame_id = 'camera_optical_frame'
            transform.transform.rotation.w = 1.0
            broadcaster.sendTransform(transform)
            with process(['ros2', 'launch', 'drone_vision', 'vision.launch.py',
                          f'camera_config:={path}', f'tag_config:={share / "config/apriltag.yaml"}',
                          'detector_tf_topic:=/vision/tag_tf']), process([
                              'ros2', 'run', 'drone_vision', 'tag_tracker', '--ros-args',
                              '-p', 'tag_id:=0', '-p', 'tag_size_m:=0.1', '-p', 'max_range_m:=10.0']):
                with process([self.camera, '--ros-args', '-p', 'scenario:=two_tags']):
                    def tracked():
                        return next((row for row in reports if row.status[0].message == 'tracked'), None)

                    self.until(tracked)
                    result = tracked()
                    self.assertEqual(result.header.frame_id, 'camera_optical_frame')
                    self.assertGreater(result.header.stamp.sec, 0)
                    self.until(lambda: any(row.header.stamp == result.header.stamp for row in detections)
                               and any(tf.header.stamp == result.header.stamp and tf.child_frame_id == 'tag36h11:0'
                                       for row in transforms for tf in row.transforms))
                    fields = {entry.key: entry.value for entry in result.status[0].values}
                    self.assertEqual(fields['id'], '0')
                    self.assertEqual(fields['child_frame'], 'tag36h11:0')
                    self.assertGreater(float(fields['z_m']), 0.0)
                    self.assertEqual(fields['uncertainty'], 'unmeasured')
                    duplicate = self.node.create_publisher(TFMessage, '/vision/tag_tf', 10)
                    try:
                        self.until(lambda: reports[-1].status[0].message == 'source_unavailable')
                    finally:
                        self.node.destroy_publisher(duplicate)
                    reports.clear()
                    self.until(tracked)
                self.until(lambda: bool(reports and reports[-1].status[0].message == 'expired'))
                self.assertFalse(any(entry.key == 'z_m' for entry in reports[-1].status[0].values))

    @unittest.skipUnless(os.environ.get('PHASE2D_APRILTAG_FIXTURES'),
                         'requires recorded AprilTag fixtures')
    def test_recorded_apriltag_frames(self):
        import cv2
        from cv_bridge import CvBridge
        import numpy as np
        from ament_index_python.packages import get_package_share_directory
        from apriltag_msgs.msg import AprilTagDetectionArray
        from sensor_msgs.msg import CameraInfo, Image

        folder = Path(os.environ['PHASE2D_APRILTAG_FIXTURES'])
        photos = sorted(folder.glob('*.jpg'))
        self.assertTrue(photos, f'No recorded JPG fixtures in {folder}')
        image_pub = self.node.create_publisher(Image, '/camera/image_raw', 2)
        info_pub = self.node.create_publisher(CameraInfo, '/camera/camera_info', 2)
        raw = []
        self.node.create_subscription(AprilTagDetectionArray, '/vision/detections', raw.append, 10)
        tag_config = Path(get_package_share_directory('drone_vision')) / 'config/apriltag.yaml'
        bridge = CvBridge()
        with process(['ros2', 'launch', 'drone_vision', 'vision.launch.py', f'tag_config:={tag_config}']):
            for photo in photos:
                with self.subTest(photo=photo.name):
                    pixels = cv2.imread(str(photo), cv2.IMREAD_GRAYSCALE)
                    self.assertIsNotNone(pixels, f'Unreadable fixture {photo}')
                    references = []
                    for line in photo.with_suffix('.txt').read_text().splitlines():
                        tag, *corners = line.split(',')
                        polygon = np.array([corner.strip().strip('()').split() for corner in corners],
                                           dtype=np.float32)
                        self.assertEqual(polygon.shape, (4, 2))
                        references.append((int(tag), polygon))
                    self.assertTrue(references)
                    height, width = pixels.shape
                    cx, cy = width / 2, height / 2
                    frame = bridge.cv2_to_imgmsg(pixels, 'mono8')
                    frame.header.frame_id = 'camera_optical_frame'
                    # Surrogate intrinsics permit detection replay. They carry no metric pose claim.
                    info = CameraInfo(width=width, height=height, distortion_model='plumb_bob',
                                      d=[0.] * 5, k=[500., 0., cx, 0., 500., cy, 0., 0., 1.],
                                      r=[1., 0., 0., 0., 1., 0., 0., 0., 1.],
                                      p=[500., 0., cx, 0., 0., 500., cy, 0., 0., 0., 1., 0.])
                    raw.clear()
                    sent = set()

                    def publish():
                        stamp = self.node.get_clock().now().to_msg()
                        frame.header.stamp = stamp
                        info.header = frame.header
                        sent.add((stamp.sec, stamp.nanosec))
                        info_pub.publish(info)
                        image_pub.publish(frame)

                    def received_scene():
                        return next((array for array in raw
                                     if (array.header.stamp.sec, array.header.stamp.nanosec) in sent), None)

                    timer = self.node.create_timer(0.1, publish)
                    try:
                        self.until(received_scene)
                    finally:
                        self.node.destroy_timer(timer)
                    result = received_scene()
                    self.assertEqual(result.header.frame_id, frame.header.frame_id)
                    unmatched = references.copy()
                    unexpected = []
                    for detection in result.detections:
                        self.assertEqual(detection.family.removeprefix('tag'), '36h11')
                        self.assertEqual(detection.hamming, 0)
                        center = (detection.centre.x, detection.centre.y)
                        match = next((index for index, (tag, polygon) in enumerate(unmatched)
                                      if tag == detection.id and cv2.pointPolygonTest(polygon, center, False) >= 0),
                                     None)
                        if match is None:
                            unexpected.append({'id': detection.id, 'center': center})
                        else:
                            del unmatched[match]
                    matched = len(references) - len(unmatched)
                    print(json.dumps(dict(fixture=photo.name, reference=len(references),
                                          matched=matched, missed=len(unmatched), unexpected=unexpected)),
                          flush=True)
                    self.assertGreater(matched, 0)
                    self.assertFalse(unexpected)

    def test_bag_video_stop_and_playback(self):
        from ament_index_python.packages import get_package_share_directory
        from sensor_msgs.msg import CameraInfo
        import yaml
        from drone_vision.recording_store import read_metadata

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            share = Path(get_package_share_directory('drone_vision'))
            config = yaml.safe_load((share / 'config/recording.yaml').read_text())
            config.update(directory=str(root / 'sessions'), video=True, topics=['/camera/camera_info'],
                          split_mib=1, session_mib=16, total_mib=32, free_mib=1)
            path = root / 'config.yaml'
            path.write_text(yaml.safe_dump(config))
            recorder = ['ros2', 'run', 'drone_vision', 'recorder', '--config', str(path)]
            with process([self.camera]):
                self.until(lambda: self.node.count_publishers('/camera/camera_info') > 0)
                with process([*recorder, 'start', '--git-commit', 'a' * 40]) as session_process:
                    frames = lambda: list(root.glob('sessions/*/video/frames.csv'))
                    self.until(lambda: bool(frames() and len(frames()[0].read_text().splitlines()) > 12),
                               timeout=20)
                    subprocess.run([*recorder, 'stop'], check=True, timeout=10)
                    self.assertEqual(session_process.wait(timeout=20), 0)
            session, = (root / 'sessions').glob('*/metadata.json')
            session = session.parent
            metadata = read_metadata(session)
            self.assertEqual(metadata['state'], 'finished')
            self.assertEqual(metadata['git_commit'], 'a' * 40)
            self.assertTrue(metadata['end_utc'].endswith('+00:00'))
            self.assertEqual(metadata['topics'], ['/camera/camera_info'])
            video, = (session / 'video').glob('*.mkv')
            codec = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                             '-show_entries', 'stream=codec_name', '-of',
                                             'default=nw=1:nk=1', video], text=True)
            self.assertEqual(codec.strip(), 'h264')
            received = []
            self.node.create_subscription(CameraInfo, '/camera/camera_info', received.append, 10)
            with process(['ros2', 'bag', 'play', str(session / 'rosbag'), '--loop']):
                self.until(lambda: len(received) >= 2)

    def test_encoder_failure_interrupted_session_and_restart(self):
        from ament_index_python.packages import get_package_prefix, get_package_share_directory
        from drone_vision.recording_store import read_metadata
        import yaml

        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            root = work / 'sessions'
            share = Path(get_package_share_directory('drone_vision'))
            config = yaml.safe_load((share / 'config/recording.yaml').read_text())
            config.update(directory=str(root), bag=False, video=True, free_mib=1)
            config['camera']['timeout_s'] = 30
            yaml_file = work / 'recording.yaml'
            yaml_file.write_text(yaml.safe_dump(config))
            encoder = work / 'ffmpeg'
            encoder.write_text('#!/bin/sh\nif [ "$1" = "-version" ]; then echo test; exit; fi\nexit 19\n')
            encoder.chmod(0o755)
            env = dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}')
            exe = Path(get_package_prefix('drone_vision')) / 'lib/drone_vision/recorder'
            recorder = [exe, '--config', yaml_file]
            start = [*recorder, 'start', '--git-commit', 'a' * 40]
            result = subprocess.run(start, env=env, timeout=12)
            self.assertEqual(result.returncode, 1)
            first, = root.glob('*/metadata.json')
            self.assertIn('Encoder exited (19)', read_metadata(first.parent)['errors'])

            ready = work / 'encoder.ready'
            encoder.write_text(f'#!/bin/sh\nif [ "$1" = "-version" ]; then echo test; exit; fi\n'
                               f'touch "{ready}"\nexec sleep 30\n')
            with process(start, env=env) as supervisor:
                self.until(ready.exists)
                supervisor.kill()
                supervisor.wait(timeout=5)
            status = subprocess.check_output([*recorder, 'status'], text=True, timeout=5)
            self.assertIn('interrupted', status)

            encoder.write_text('#!/bin/sh\nif [ "$1" = "-version" ]; then echo test; exit; fi\nexit 19\n')
            self.assertEqual(subprocess.run(start, env=env, timeout=12).returncode, 1)
            self.assertEqual(len(list(root.glob('*/metadata.json'))), 3)
