"""ROS contract tests use an isolated peer, never a physical vehicle."""
import time
import unittest
import json
import launch
import launch_ros.actions
import launch_testing.actions
import pytest
import rclpy
from rclpy.clock import Clock, ClockType
from px4_interface_node.msg import DroneState
from px4_interface_node.srv import ExecuteCommand as C
from px4_msgs.msg import VehicleAttitude
from safety_monitor.msg import SafetyStatus as S
from state_machine_manager.msg import MissionState as M, NativeLaunchStatus as N
from std_srvs.srv import Trigger

P = '/test_throw'


@pytest.mark.launch_test
def generate_test_description():
    endpoints = ['/drone/state', '/drone/safety_status', '/drone/mission_state',
                 '/simulation/native_launch_status', '/fmu/out/vehicle_attitude',
                 '/drone/execute_command'] + ['/drone/mission/' + s for s in ['start','abort','reset']]
    return launch.LaunchDescription([
        launch_ros.actions.Node(package='state_machine_manager', executable='throw_launch_manager',
                                parameters=[{'manual_wing_state':'deployed_latched'}],
                                remappings=[(s, P+s) for s in endpoints], output='screen'),
        launch_testing.actions.ReadyToTest()])


class TestThrowNode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init(); cls.node = rclpy.create_node('throw_contract_peer')
        cls.states = []; cls.commands = []; cls.requests = []
        cls.sub = cls.node.create_subscription(M, P+'/drone/mission_state', cls.states.append, 10)
        cls.dp = cls.node.create_publisher(DroneState, P+'/drone/state', 1)
        cls.sp = cls.node.create_publisher(S, P+'/drone/safety_status', 1)
        cls.np = cls.node.create_publisher(N, P+'/simulation/native_launch_status', 1)
        cls.ap = cls.node.create_publisher(VehicleAttitude, P+'/fmu/out/vehicle_attitude', 1)
        cls.peer = cls.node.create_service(C, P+'/drone/execute_command', cls.command)
        cls.clients = {s:cls.node.create_client(Trigger, P+'/drone/mission/'+s) for s in ['start','abort','reset']}
        for client in cls.clients.values(): assert client.wait_for_service(timeout_sec=10)
        cls.enabled = False
        cls.timer = cls.node.create_timer(0.04, cls.publish, clock=Clock(clock_type=ClockType.STEADY_TIME))

    @classmethod
    def command(cls, request, response):
        cls.commands.append(request.command)
        cls.requests.append((request.command, request.mode))
        response.request_id = len(cls.requests); response.command = request.command
        response.ack_result = 2 if cls.reject else 0
        response.accepted = response.success = not cls.reject
        response.status_fresh = True
        response.result = C.Response.REJECTED if cls.reject else C.Response.SUCCESS
        response.message = 'isolated peer response'
        if not cls.reject:
            if request.command == C.Request.SET_MODE: cls.drone.flight_mode = request.mode
            if request.command == C.Request.ARM: cls.drone.armed = True
            if request.command == C.Request.DISARM: cls.drone.armed = False
        if request.command == C.Request.ARM:
            cls.arm_pending_until = time.monotonic() + cls.arm_pending_duration
        response.armed = cls.drone.armed
        response.current_mode = cls.drone.flight_mode
        return response

    @classmethod
    def publish(cls):
        if not cls.enabled: return
        stamp = Clock(clock_type=ClockType.SYSTEM_TIME).now().to_msg()
        cls.drone.last_update_time = stamp
        cls.drone.command_pending = time.monotonic() < cls.arm_pending_until
        cls.safety.timestamp = stamp
        if cls.telemetry: cls.dp.publish(cls.drone)
        cls.safety.phase = S.FLIGHT if cls.drone.armed else S.GROUNDED
        cls.safety.landed = cls.drone.landed
        cls.safety.launch_permitted = not cls.drone.armed and cls.safety.level == S.READY
        cls.safety.autonomous_flight_permitted = cls.drone.armed
        cls.sp.publish(cls.safety)
        timestamp = time.monotonic_ns()//1000
        if cls.native_enabled:
            n = N(); n.px4_timestamp = timestamp; n.armed = cls.drone.armed; n.lockdown = cls.lockdown
            native_ns = time.time_ns()+cls.native_offset_ns
            n.source_stamp.sec = native_ns//1000000000; n.source_stamp.nanosec = native_ns%1000000000
            n.sample_age_us = cls.native_age_us; n.sample_age_valid = cls.native_age_valid
            cls.np.publish(n)
        a = VehicleAttitude(); a.timestamp = (cls.attitude_frozen_us if cls.attitude_frozen_us is not None
            else time.time_ns()//1000 + cls.attitude_offset_us); a.q = cls.quaternion
        if cls.attitude_enabled: cls.ap.publish(a)

    def spin(self, seconds=0.3):
        deadline = time.monotonic()+seconds
        while time.monotonic() < deadline: rclpy.spin_once(self.node, timeout_sec=0.01)

    def until(self, predicate, timeout=5):
        deadline = time.monotonic()+timeout
        while not predicate():
            self.assertLess(time.monotonic(), deadline, 'contract condition timed out')
            rclpy.spin_once(self.node, timeout_sec=0.01)

    def call(self, name):
        future = self.clients[name].call_async(Trigger.Request())
        self.until(future.done); return future.result()

    def setUp(self):
        cls = type(self)
        if cls.enabled:
            # Preserve the old command's actual mock state until its response
            # and the matching telemetry have completed the coordinator handoff.
            # Replacing armed LAND with disarmed LOITER first can wedge that latch.
            cls.telemetry = cls.native_enabled = cls.attitude_enabled = True
            deadline = time.monotonic()+5
            while True:
                response = self.call('reset')
                if response.message != 'Command/state handoff still pending': break
                self.assertLess(time.monotonic(), deadline, response.message)
                self.spin(.05)
        cls.reject = False; cls.telemetry = True; cls.native_enabled = True; cls.attitude_enabled = True
        cls.lockdown = True; cls.quaternion = [1.,0.,0.,0.]
        cls.arm_pending_duration = 0.; cls.arm_pending_until = 0.
        cls.attitude_offset_us = 0
        cls.native_offset_ns = 0; cls.attitude_frozen_us = None
        cls.native_age_us = 0; cls.native_age_valid = True
        d = DroneState()
        for name in ['status_fresh','local_position_fresh','land_detected_fresh','failsafe_flags_fresh',
                     'battery_fresh','position_valid','ready_to_arm','pre_flight_checks_pass','safety_off','landed']:
            setattr(d, name, True)
        d.flight_mode = 'LOITER'; d.battery_remaining = 0.8
        cls.drone = d; cls.safety = S(); cls.safety.level = S.READY; cls.safety.telemetry_healthy = True
        cls.enabled = True; self.spin(0.4)
        if self.states[-1].mission_active:
            response = self.call('abort'); self.assertTrue(response.success, response.message)
            self.until(lambda: self.states[-1].current_state in (M.ABORTED, M.FAULT))
        if self.states[-1].current_state in [M.ABORTED,M.FAULT]:
            self.assertTrue(self.call('reset').success)
        self.until(lambda: self.states[-1].current_state == M.STANDBY and
                   self.states[-1].telemetry_fresh and self.states[-1].safety_fresh)
        cls.commands.clear(); cls.requests.clear()
        self.state_start = len(self.states)

    def target_reached(self, assertions):
        print('QA_TARGET '+json.dumps(dict(test=self._testMethodName,
            assertions=assertions, reached_states=sorted(set(
                s.state_name for s in self.states[self.state_start:])), requests=self.requests)), flush=True)

    def arm(self):
        response = self.call('start')
        self.assertTrue(response.success, response.message)
        self.until(lambda: self.states[-1].current_state == M.ARMED_WAITING)
        self.assertTrue(self.states[-1].telemetry_fresh and self.states[-1].safety_fresh)
        self.assertEqual(self.requests[:3], [(C.Request.RUN_PREFLIGHT_CHECKS, ''),
                                             (C.Request.SET_MODE, 'LOITER'), (C.Request.ARM, '')])

    def test_00_ambiguous_safety_source_refuses_cached_readiness(self):
        other = self.node.create_publisher(S, P+'/drone/safety_status', 1)
        try:
            self.spin(.18)
            response = self.call('start')
            self.assertFalse(response.success)
            self.spin(.12)
            self.assertEqual(self.requests, [])
            self.target_reached(['conflicting_safety_writer', 'no_preflight_dispatch'])
        finally:
            self.node.destroy_publisher(other)

    def test_01_no_automatic_arming(self):
        self.spin(); self.assertFalse(self.drone.armed); self.assertEqual(self.commands, [])

    def test_02_safety_denial(self):
        type(self).safety.level = S.BLOCKED; self.spin()
        self.assertFalse(self.call('start').success); self.assertEqual(self.commands, [])

    def test_03_command_rejection(self):
        type(self).reject = True; self.assertTrue(self.call('start').success)
        self.until(lambda: self.states[-1].current_state == M.ABORTED)
        self.assertNotIn(C.Request.ARM, self.commands)
        self.assertIn(C.Request.RUN_PREFLIGHT_CHECKS, self.commands)
        self.target_reached(['PREFLIGHT_command_rejected', 'ABORTED', 'no_ARM'])

    def test_04_abort_before_release(self):
        self.arm(); self.assertTrue(self.call('abort').success)
        self.until(lambda: self.states[-1].current_state == M.ABORTED)
        self.assertFalse(self.drone.armed); self.assertIn(C.Request.DISARM, self.commands)

    def test_05_airborne_alone_does_not_prove_native_detection(self):
        self.arm(); type(self).drone.landed = False; self.spin(0.3)
        self.assertEqual(self.states[-1].current_state, M.ARMED_WAITING)

    def test_06_native_observer_loss(self):
        self.arm(); type(self).native_enabled = False
        self.until(lambda: self.states[-1].current_state == M.RECOVERY)
        self.assertNotEqual(self.states[-1].current_state, M.THROW_LAUNCH)

    def test_07_telemetry_loss(self):
        self.arm(); type(self).telemetry = False
        self.until(lambda: self.states[-1].current_state == M.RECOVERY)

    def test_08_native_detection_and_stabilization(self):
        self.arm(); type(self).lockdown = False; type(self).drone.landed = False
        self.until(lambda: self.states[-1].current_state == M.STANDBY)
        self.assertEqual(self.states[-1].mission_result, M.RESULT_SUCCEEDED)
        current = self.states[self.state_start:]
        self.assertTrue(any(s.current_state == M.THROW_LAUNCH for s in current))
        self.assertTrue(any(s.current_state == M.STABILIZE for s in current))
        self.assertFalse(any(s.current_state == M.SEARCH_TAG for s in current))
        self.assertFalse(self.call('start').success)

    def test_09_unfavorable_attitude_cannot_complete(self):
        self.arm(); type(self).lockdown = False; type(self).drone.landed = False
        type(self).quaternion = [0.,1.,0.,0.]
        self.until(lambda: self.states[-1].current_state == M.STABILIZE)
        self.spin(1.2); self.assertEqual(self.states[-1].current_state, M.STABILIZE)

    def test_10_rejected_airborne_land_faults_without_forced_disarm(self):
        self.arm(); type(self).lockdown = False; type(self).drone.landed = False
        type(self).quaternion = [0.,1.,0.,0.]
        self.until(lambda: self.states[-1].current_state == M.STABILIZE)
        type(self).reject = True; self.assertTrue(self.call('abort').success)
        self.until(lambda: len([r for r in self.requests if r == (C.Request.SET_MODE, 'LAND')]) == 3, 8)
        self.until(lambda: self.states[-1].current_state == M.FAULT, 35)
        self.assertTrue(self.drone.armed)
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.assertEqual(len([r for r in self.requests if r == (C.Request.SET_MODE, 'LAND')]), 3)
        self.assertEqual(self.states[-1].mission_result, M.RESULT_FAILED)
        self.target_reached(['ARMED_WAITING', 'STABILIZE', 'three_LAND_rejections',
                             'armed_FAULT_failure', 'no_forced_disarm'])

    def test_11_expired_attitude_cannot_stabilize(self):
        self.arm(); type(self).attitude_enabled = False
        type(self).lockdown = False; type(self).drone.landed = False
        self.until(lambda: self.states[-1].current_state == M.STABILIZE)
        self.spin(1.2)
        self.assertEqual(self.states[-1].current_state, M.RECOVERY)
        self.target_reached(['ARMED_WAITING', 'STABILIZE', 'attitude_expired', 'no_stabilization', 'early_RECOVERY'])

    def test_12_arm_reply_precedes_pending_state_handoff(self):
        # Independent DDS streams may expose armed/native lockdown before the
        # aggregate pending=false report catches up with the service response.
        type(self).arm_pending_duration = .25
        self.arm()
        self.assertFalse(self.drone.command_pending)
        self.assertFalse(any(s.current_state in (M.RECOVERY, M.ABORTED, M.FAULT)
                             for s in self.states[self.state_start:]))
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.target_reached(['armed_lockdown_with_pending_state', 'wait_for_command_handoff',
                             'ARMED_WAITING', 'no_recovery_or_disarm'])

    def test_13_advancing_old_attitude_starts_recovery(self):
        self.arm(); type(self).attitude_offset_us = -800000
        type(self).lockdown = False; type(self).drone.landed = False
        self.until(lambda: self.states[-1].current_state == M.RECOVERY, 3)
        self.assertFalse(any(s.current_state == M.STANDBY and s.mission_result == M.RESULT_SUCCEEDED
                             for s in self.states[self.state_start:]))
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.target_reached(['advancing_old_attitude_rejected', 'RECOVERY', 'no_stabilization', 'no_disarm'])

    def test_14_future_attitude_cannot_renew_stabilization(self):
        self.arm(); type(self).attitude_offset_us = 1000000
        type(self).lockdown = False; type(self).drone.landed = False
        self.until(lambda: self.states[-1].current_state == M.RECOVERY, 3)
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.target_reached(['future_attitude_rejected', 'RECOVERY', 'no_disarm'])

    def test_15_advancing_old_native_status_cannot_confirm_launch(self):
        self.arm(); type(self).native_offset_ns = -2000000000
        self.until(lambda: self.states[-1].current_state == M.RECOVERY, 3)
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.target_reached(['advancing_old_native_rejected', 'RECOVERY', 'no_disarm_without_fresh_native'])

    def test_16_future_native_status_cannot_renew_lease(self):
        self.arm(); type(self).native_offset_ns = 1000000000
        self.until(lambda: self.states[-1].current_state == M.RECOVERY, 3)
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.target_reached(['future_native_rejected', 'RECOVERY', 'no_disarm_without_fresh_native'])

    def test_17_repeated_attitude_expires_after_unlock(self):
        self.arm(); type(self).attitude_frozen_us = time.time_ns()//1000
        type(self).lockdown = False; type(self).drone.landed = False
        self.until(lambda: self.states[-1].current_state == M.RECOVERY, 3)
        self.assertNotIn(C.Request.DISARM, self.commands)
        self.target_reached(['repeated_attitude_does_not_renew_lease', 'RECOVERY', 'no_disarm'])

    def test_18_inverted_held_attitude_refuses_start(self):
        type(self).quaternion = [0.,1.,0.,0.]; self.spin(.2)
        self.assertFalse(self.call('start').success)
        self.spin(.2); self.assertEqual(self.commands,[])
        self.target_reached(['unstable_held_attitude', 'start_denied', 'no_PX4_command'])

    def test_19_old_native_sample_with_fresh_query_is_rejected(self):
        self.arm(); type(self).native_age_us = 2000000
        self.until(lambda: self.states[-1].current_state == M.RECOVERY,3)
        self.assertNotIn(C.Request.DISARM,self.commands)
        self.target_reached(['fresh_query_does_not_renew_old_native_sample','RECOVERY','no_disarm'])

    def test_20_unknown_native_age_is_not_verified(self):
        self.arm(); type(self).native_age_valid = False
        self.until(lambda: self.states[-1].current_state == M.RECOVERY,3)
        self.assertNotIn(C.Request.DISARM,self.commands)
        self.target_reached(['unknown_native_age_rejected','RECOVERY','no_disarm'])

    @classmethod
    def tearDownClass(cls):
        cls.node.destroy_node(); rclpy.shutdown()
