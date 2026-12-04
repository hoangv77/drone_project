"""Unknown or unlatched manual readiness never authorizes a PX4 request."""
import json
import time
import unittest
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


@pytest.mark.launch_test
def generate_test_description():
    endpoints=['/drone/state','/drone/safety_status','/drone/mission_state',
               '/drone/command_mission','/simulation/native_launch_status',
               '/fmu/out/vehicle_attitude','/drone/execute_command']
    endpoints += ['/drone/mission/'+name for name in ('start','abort','reset')]
    nodes=[]
    for state in ('unknown','unlatched'):
        prefix='/test_readiness/'+state
        nodes.append(launch_ros.actions.Node(package='state_machine_manager',
            executable='throw_launch_manager',namespace=prefix,
            parameters=[{'manual_wing_state':state}],
            remappings=[(topic,prefix+topic) for topic in endpoints],output='screen'))
    return launch.LaunchDescription([*nodes,launch_testing.actions.ReadyToTest()])


class ReadinessTests(unittest.TestCase):
    def test_unknown_and_unlatched_refuse_without_commands(self):
        rclpy.init(); node=rclpy.create_node('manual_readiness_peer')
        requests=[]; states={state:[] for state in ('unknown','unlatched')}
        publishers={}; clients={}; handles=[]
        for state in states:
            prefix='/test_readiness/'+state
            publishers[state]=[node.create_publisher(kind,prefix+topic,1) for kind,topic in
                ((DroneState,'/drone/state'),(S,'/drone/safety_status'),
                 (N,'/simulation/native_launch_status'),(VehicleAttitude,'/fmu/out/vehicle_attitude'))]
            handles.append(node.create_subscription(M,prefix+'/drone/mission_state',states[state].append,10))
            def command(req,res,state=state):
                requests.append((state,req.command)); res.result=C.Response.REJECTED
                return res
            handles.append(node.create_service(C,prefix+'/drone/execute_command',command))
            clients[state]=node.create_client(Trigger,prefix+'/drone/mission/start')

        def publish():
            stamp=Clock(clock_type=ClockType.SYSTEM_TIME).now().to_msg()
            for pubs in publishers.values():
                d=DroneState(); d.last_update_time=stamp; d.flight_mode='LOITER'; d.battery_remaining=.8
                for field in ('status_fresh','local_position_fresh','land_detected_fresh','failsafe_flags_fresh',
                              'battery_fresh','position_valid','ready_to_arm','pre_flight_checks_pass',
                              'safety_off','landed'):setattr(d,field,True)
                s=S(); s.timestamp=stamp; s.level=S.READY; s.phase=S.GROUNDED
                s.telemetry_healthy=s.landed=s.launch_permitted=True
                n=N(); n.source_stamp=stamp; n.px4_timestamp=time.monotonic_ns()//1000; n.lockdown=True
                n.sample_age_valid=True
                a=VehicleAttitude(); a.timestamp=time.time_ns()//1000; a.q=[1.,0.,0.,0.]
                for pub,message in zip(pubs,(d,s,n,a)):pub.publish(message)

        timer=node.create_timer(.04,publish,clock=Clock(clock_type=ClockType.STEADY_TIME))
        def until(predicate):
            deadline=time.monotonic()+5
            while not predicate():
                self.assertLess(time.monotonic(),deadline)
                rclpy.spin_once(node,timeout_sec=.01)
        try:
            for client in clients.values():self.assertTrue(client.wait_for_service(timeout_sec=10))
            until(lambda: all(rows and rows[-1].telemetry_fresh and rows[-1].safety_fresh
                              for rows in states.values()))
            for state,client in clients.items():
                future=client.call_async(Trigger.Request()); until(future.done)
                self.assertFalse(future.result().success,state)
                self.assertIn('deployed/latched',future.result().message)
            self.assertEqual(requests,[])
            print('QA_TARGET '+json.dumps(dict(test=self._testMethodName,
                assertions=['unknown_wings_refused','unlatched_wings_refused','no_PX4_request'])),flush=True)
        finally:
            node.destroy_node();rclpy.shutdown()
