"""Delayed ARM service reply in an isolated mock graph; no physical endpoint."""
import json
import time
import unittest

import launch
import launch_ros.actions
import launch_testing.actions
import pytest
import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.clock import Clock, ClockType
from rclpy.task import Future
from px4_interface_node.msg import DroneState
from px4_interface_node.srv import ExecuteCommand as C
from px4_msgs.msg import VehicleAttitude
from safety_monitor.msg import SafetyStatus as S
from state_machine_manager.msg import MissionState as M, NativeLaunchStatus as N
from std_srvs.srv import Trigger

P = '/test_throw_uncertain'


@pytest.mark.launch_test
def generate_test_description():
    endpoints = ['/drone/state', '/drone/safety_status', '/drone/mission_state',
                 '/drone/command_mission', '/simulation/native_launch_status',
                 '/fmu/out/vehicle_attitude', '/drone/execute_command']
    endpoints += ['/drone/mission/' + s for s in ('start', 'abort', 'reset')]
    return launch.LaunchDescription([
        launch_ros.actions.Node(package='state_machine_manager', executable='throw_launch_manager',
                                parameters=[{'manual_wing_state':'deployed_latched'}],
                                remappings=[(s, P+s) for s in endpoints], output='screen'),
        launch_testing.actions.ReadyToTest()])


class TestUncertainResponse(unittest.TestCase):
    def test_delayed_arm_reply_stops_progress_and_never_retries_arm(self):
        rclpy.init()
        node = rclpy.create_node('uncertain_response_peer')
        states = []; requests = []; held = Future()
        drone = DroneState()
        for key in ('status_fresh', 'local_position_fresh', 'land_detected_fresh',
                    'failsafe_flags_fresh', 'battery_fresh', 'position_valid', 'ready_to_arm',
                    'pre_flight_checks_pass', 'safety_off', 'landed'):
            setattr(drone, key, True)
        drone.flight_mode = 'LOITER'; drone.battery_remaining = .8
        dp = node.create_publisher(DroneState, P+'/drone/state', 1)
        sp = node.create_publisher(S, P+'/drone/safety_status', 1)
        np = node.create_publisher(N, P+'/simulation/native_launch_status', 1)
        ap = node.create_publisher(VehicleAttitude, P+'/fmu/out/vehicle_attitude', 1)
        sub = node.create_subscription(M, P+'/drone/mission_state', states.append, 10)

        def publish():
            stamp = Clock(clock_type=ClockType.SYSTEM_TIME).now().to_msg()
            drone.last_update_time = stamp; dp.publish(drone)
            s = S(); s.timestamp = stamp; s.level = S.READY; s.telemetry_healthy = True
            s.phase = S.FLIGHT if drone.armed else S.GROUNDED
            s.landed = drone.landed; s.launch_permitted = not drone.armed
            s.autonomous_flight_permitted = drone.armed; sp.publish(s)
            n = N(); n.px4_timestamp = time.monotonic_ns()//1000
            n.source_stamp = stamp
            n.sample_age_valid = True
            n.armed = drone.armed; n.lockdown = True; np.publish(n)
            a = VehicleAttitude(); a.timestamp = time.time_ns()//1000; a.q = [1., 0., 0., 0.]
            ap.publish(a)

        async def command(request, response):
            requests.append((request.command, request.mode))
            if request.command == C.Request.ARM:
                # PX4 state changes while the adapter's response is withheld.
                drone.armed = True
                await held
            elif request.command == C.Request.DISARM:
                drone.armed = False
            elif request.command == C.Request.SET_MODE:
                drone.flight_mode = request.mode
            response.request_id = len(requests); response.command = request.command
            response.success = response.accepted = response.status_fresh = True
            response.result = C.Response.SUCCESS; response.ack_result = 0
            response.armed = drone.armed; response.current_mode = drone.flight_mode
            response.message = 'isolated confirmed command; ARM reply deliberately delayed'
            return response

        service = node.create_service(C, P+'/drone/execute_command', command,
                                      callback_group=ReentrantCallbackGroup())
        timer = node.create_timer(.04, publish, clock=Clock(clock_type=ClockType.STEADY_TIME))
        clients = {s:node.create_client(Trigger, P+'/drone/mission/'+s) for s in ('start', 'reset')}

        def until(predicate, timeout=5):
            deadline = time.monotonic()+timeout
            while not predicate():
                self.assertLess(time.monotonic(), deadline, 'Uncertain-response target not reached')
                rclpy.spin_once(node, timeout_sec=.01)

        def call(name):
            future = clients[name].call_async(Trigger.Request())
            until(future.done)
            return future.result()

        try:
            for client in clients.values():
                self.assertTrue(client.wait_for_service(timeout_sec=10))
            until(lambda: states and states[-1].telemetry_fresh and states[-1].safety_fresh)
            self.assertEqual(states[-1].current_state, M.STANDBY)
            result = call('start'); self.assertTrue(result.success, result.message)
            until(lambda: any(k == C.Request.ARM for k, _ in requests))
            self.assertTrue(drone.armed)
            until(lambda: states[-1].current_state == M.RECOVERY, 12)
            self.assertIn('outcome uncertain', states[-1].transition_reason)
            self.assertFalse(call('reset').success)
            deadline = time.monotonic()+1.2
            while time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=.01)
            self.assertEqual(sum(k == C.Request.ARM for k, _ in requests), 1)
            self.assertNotIn(C.Request.DISARM, [k for k, _ in requests])
            self.assertFalse(any(s.current_state in (M.THROW_LAUNCH, M.STABILIZE) for s in states))
            held.set_result(None)
            until(lambda: states[-1].current_state == M.ABORTED)
            self.assertFalse(drone.armed)
            self.assertEqual(sum(k == C.Request.ARM for k, _ in requests), 1)
            self.assertEqual(sum(k == C.Request.DISARM for k, _ in requests), 1)
            print('QA_TARGET '+json.dumps(dict(test=self._testMethodName,
                prerequisites=['fresh_sources', 'operator_start', 'ARM_dispatched'],
                assertions=['uncertain_response_RECOVERY', 'reset_denied', 'no_ARM_retry',
                            'no_disarm_while_pending', 'late_reply_no_launch', 'safe_ground_ABORTED'],
                reached_states=sorted(set(s.state_name for s in states)), requests=requests)), flush=True)
        finally:
            if not held.done(): held.cancel()
            node.destroy_node(); rclpy.shutdown()
