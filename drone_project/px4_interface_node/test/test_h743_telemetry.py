"""Pinned stable telemetry with unconditional passive command refusal, using DDS mocks."""
from pathlib import Path
import subprocess
import time
import unittest

from ament_index_python.packages import get_package_prefix
import launch
import launch_ros.actions
import launch_testing
import launch_testing.actions
import launch_testing.asserts
import pytest
import rclpy
from rcl_interfaces.srv import GetParameters, SetParameters
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from px4_interface_node.msg import DroneState
from px4_interface_node.srv import ExecuteCommand
from px4_msgs.msg import BatteryStatus, FailsafeFlags, SensorGps, VehicleLandDetected
from px4_msgs.msg import VehicleLocalPosition, VehicleOdometry, VehicleStatus

PROFILE = (Path(get_package_prefix('px4_interface_node')) /
           'share/px4_interface_node/compatibility_profile').read_text().strip()
if PROFILE not in ('h743_v2_px4_1_18_passive', 'nxt_dual_px4_1_18_passive'):
    raise RuntimeError('Stable passive telemetry test requires a pinned stable passive overlay')
P = '/test_h743_px4'
RAW = dict(vehicle_status_v4=VehicleStatus, vehicle_local_position_v1=VehicleLocalPosition,
           vehicle_odometry=VehicleOdometry, vehicle_gps_position=SensorGps,
           failsafe_flags=FailsafeFlags, battery_status_v1=BatteryStatus,
           vehicle_land_detected=VehicleLandDetected)


@pytest.mark.launch_test
def generate_test_description():
    endpoints = ['/fmu/out/' + name for name in RAW]
    endpoints += ['/drone/state', '/drone/execute_command', '/drone/set_flight_mode',
                  '/fmu/in/vehicle_command', '/fmu/out/vehicle_command_ack_v1']
    node = launch_ros.actions.Node(
        package='px4_interface_node', executable='px4_interface_node', name='h743_interface_test',
        parameters=[{'compatibility_profile': PROFILE, 'read_only': False, 'sitl_commands': True}],
        remappings=[(name, P + name) for name in endpoints], output='screen')
    return launch.LaunchDescription([node, launch_testing.actions.ReadyToTest()])


class TestH743Telemetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()
        cls.node = rclpy.create_node('h743_mock_peer')
        cls.pubs = {name: cls.node.create_publisher(kind, P + '/fmu/out/' + name, qos_profile_sensor_data)
                    for name, kind in RAW.items()}
        cls.states = []
        cls.sub = cls.node.create_subscription(DroneState, P + '/drone/state', cls.states.append, 10)
        cls.command = cls.node.create_client(ExecuteCommand, P + '/drone/execute_command')
        assert cls.command.wait_for_service(timeout_sec=10)

    @classmethod
    def tearDownClass(cls):
        cls.node.destroy_node()
        rclpy.shutdown()

    def until(self, predicate, timeout=6):
        deadline = time.monotonic() + timeout
        while not predicate():
            self.assertLess(time.monotonic(), deadline, 'DDS condition timed out')
            rclpy.spin_once(self.node, timeout_sec=0.02)

    def call(self, client, request):
        future = client.call_async(request)
        self.until(future.done)
        return future.result()

    def test_passive_modern_telemetry(self):
        self.until(lambda: self.states and all(p.get_subscription_count() == 1 for p in self.pubs.values()))
        get = self.node.create_client(GetParameters, '/h743_interface_test/get_parameters')
        self.assertTrue(get.wait_for_service(timeout_sec=5))
        response = self.call(get, GetParameters.Request(names=['read_only', 'compatibility_profile']))
        self.assertTrue(response.values[0].bool_value)
        self.assertEqual(response.values[1].string_value, PROFILE)
        setter = self.node.create_client(SetParameters, '/h743_interface_test/set_parameters')
        self.assertTrue(setter.wait_for_service(timeout_sec=5))
        for name, value in [('read_only', False), ('compatibility_profile', 'modern_px4')]:
            result = self.call(setter, SetParameters.Request(parameters=[
                Parameter(name, value=value).to_parameter_msg()]))
            self.assertFalse(result.results[0].successful)

        messages = {name: kind() for name, kind in RAW.items()}
        status = messages['vehicle_status_v4']
        status.system_id = status.component_id = 1
        status.arming_state = VehicleStatus.ARMING_STATE_DISARMED
        status.nav_state = VehicleStatus.NAVIGATION_STATE_AUTO_LOITER
        status.pre_flight_checks_pass = status.safety_off = True
        local = messages['vehicle_local_position_v1']
        local.xy_valid = local.z_valid = local.v_xy_valid = local.v_z_valid = True
        gps = messages['vehicle_gps_position']
        gps.fix_type, gps.latitude_deg, gps.longitude_deg = 3, 41.0, -87.0
        messages['battery_status_v1'].connected = True
        messages['battery_status_v1'].remaining = 0.8
        messages['vehicle_land_detected'].landed = True
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            for name, message in messages.items():
                message.timestamp = time.time_ns() // 1000
                self.pubs[name].publish(message)
            rclpy.spin_once(self.node, timeout_sec=0.03)
        self.until(lambda: self.states[-1].gps_valid and self.states[-1].battery_fresh)
        state = self.states[-1]
        self.assertTrue(state.land_detected_fresh and state.landed and state.position_valid)
        self.assertAlmostEqual(state.battery_remaining, 0.8)
        self.assertEqual(state.flight_mode, 'LOITER')
        self.assertFalse(state.ready_to_arm or state.command_pending)
        for kind in (ExecuteCommand.Request.ARM, ExecuteCommand.Request.DISARM,
                     ExecuteCommand.Request.RUN_PREFLIGHT_CHECKS, ExecuteCommand.Request.SET_MODE):
            response = self.call(self.command, ExecuteCommand.Request(command=kind, mode='LOITER'))
            self.assertFalse(response.success or response.accepted)
            self.assertEqual(response.result, ExecuteCommand.Response.REJECTED)
            self.assertIn('read-only', response.message)
        self.assertEqual(self.node.count_publishers(P + '/fmu/in/vehicle_command'), 0)
        self.assertEqual(self.node.count_subscribers(P + '/fmu/out/vehicle_command_ack_v1'), 0)

        # Repeated source stamps cannot renew freshness, even with healthy values.
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline:
            for name, message in messages.items():
                self.pubs[name].publish(message)
            rclpy.spin_once(self.node, timeout_sec=0.03)
        self.until(lambda: not self.states[-1].battery_fresh and not self.states[-1].status_fresh)
        self.assertFalse(self.states[-1].ready_to_arm)

    def test_runtime_profile_mismatch(self):
        binary = Path(get_package_prefix('px4_interface_node')) / 'lib/px4_interface_node/px4_interface_node'
        result = subprocess.run(['bash', '-c', 'ulimit -c 0; exec "$@"', 'mismatch', str(binary),
                                 '--ros-args', '-r', '__node:=h743_mismatch', '-p',
                                 'compatibility_profile:=modern_px4'], capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('differs from compiled firmware contract', result.stderr)


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):
    def test_clean_exit(self, proc_info):
        launch_testing.asserts.assertExitCodes(proc_info)
