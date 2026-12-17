"""Launch the CM5 monitoring stack with fixed command and mission interlocks."""
from pathlib import Path
import json
import sys
import time

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, LogInfo, OpaqueFunction
from launch.actions import RegisterEventHandler, TimerAction
from launch.event_handlers import OnProcessExit, OnShutdown
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import rclpy
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hardware_health import HealthObserver


def generate_launch_description():
    safety = Path(get_package_share_directory('safety_monitor'))
    mission = Path(get_package_share_directory('state_machine_manager'))
    health_config = Path('/etc/drone/hardware-health.json')
    if not health_config.is_file():
        health_config = Path(__file__).resolve().parents[1] / 'config/hardware-health.json'
    nodes = [
        Node(package='px4_interface_node', executable='px4_interface_node', output='screen',
             parameters=[{'read_only': True, 'sitl_commands': False, 'use_sim_time': False,
                          'compatibility_profile': LaunchConfiguration('compatibility_profile')}]),
        Node(package='safety_monitor', executable='safety_monitor', output='screen',
             parameters=[LaunchConfiguration('safety_config'),
                         {'use_sim_time': False, 'publish_command_safety': False}]),
        Node(package='state_machine_manager', executable='state_machine_manager', output='screen',
             parameters=[LaunchConfiguration('mission_config'), {
                 'monitor_only': True, 'enable_stage_feedback': False, 'use_sim_time': False,
             }]),
    ]

    def start(context):
        graph_context = Context()
        rclpy.init(args=[], context=graph_context)
        probe = rclpy.create_node('onboard_graph_guard', context=graph_context,
                                  enable_rosout=False, start_parameter_services=False)
        executor = SingleThreadedExecutor(context=graph_context)
        executor.add_node(probe)
        closed = False
        health_config = Path(LaunchConfiguration('health_config').perform(context))
        observer = HealthObserver(probe, json.loads(health_config.read_text()))

        def health(_):
            executor.spin_once(timeout_sec=0.0)
            observer.tick()
            return [TimerAction(period=0.2, actions=[OpaqueFunction(function=health)])]

        def conflict(starting):
            managers = [name for name, _ in probe.get_node_names_and_namespaces()
                        if name in ('state_machine_manager', 'throw_launch_manager')]
            outbound = any(topic.startswith('/fmu/in/') and probe.count_publishers(topic)
                           for topic, _ in probe.get_topic_names_and_types())
            return ('throw_launch_manager' in managers or len(managers) > int(not starting)
                    or probe.count_publishers('/drone/mission_state') > int(not starting)
                    or probe.count_publishers('/drone/state') > int(not starting)
                    or probe.count_publishers('/drone/safety_status') > int(not starting)
                    or outbound)

        def close(_):
            nonlocal closed
            if not closed:
                closed = True
                executor.remove_node(probe)
                executor.shutdown()
                observer.close()
                probe.destroy_node()
                if graph_context.ok():
                    graph_context.shutdown()

        def required_node_exited(_, launch_context):
            if not launch_context.is_shutdown:
                return [EmitEvent(event=Shutdown(reason='Required onboard node exited'))]

        def watch(_):
            if conflict(False):
                return [EmitEvent(event=Shutdown(reason='Conflicting ROS flight endpoint detected'))]
            return [TimerAction(period=2.0, actions=[OpaqueFunction(function=watch)])]

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if conflict(True):
                close(context)
                raise RuntimeError('Use a dedicated ROS domain and stop conflicting managers or command publishers')
            time.sleep(0.1)
        return [
            RegisterEventHandler(OnShutdown(on_shutdown=[OpaqueFunction(function=close)])),
            *[RegisterEventHandler(OnProcessExit(
                target_action=node, on_exit=required_node_exited))
              for node in nodes],
            LogInfo(msg='CM5 monitoring only. PX4 commands and mission requests are disabled.'),
            *nodes,
            TimerAction(period=0.2, actions=[OpaqueFunction(function=health)]),
            TimerAction(period=2.0, actions=[OpaqueFunction(function=watch)]),
        ]

    return LaunchDescription([
        DeclareLaunchArgument('compatibility_profile', choices=['modern_px4', 'legacy_1_14_passive']),
        DeclareLaunchArgument('health_config', default_value=str(health_config)),
        DeclareLaunchArgument('safety_config', default_value=str(safety / 'config/safety_monitor.yaml')),
        DeclareLaunchArgument('mission_config', default_value=str(mission / 'config/mission.yaml')),
        OpaqueFunction(function=start),
    ])
