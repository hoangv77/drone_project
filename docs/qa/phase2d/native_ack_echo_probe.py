#!/usr/bin/env python3
"""Exercise native PX4 return-address echo with preflight checks in an offline SITL fixture."""
from dataclasses import dataclass
import argparse
import json
import os
from pathlib import Path
import socket
import sys
import time
from uuid import UUID, uuid4

DOMAIN = '76'
PREFLIGHT = 401
SYSTEM = 1


class EchoSession:
    def __init__(self, identity: UUID):
        self.identity = identity
        self.slot = 1 + identity.int % 63
        self.sequence = 0

    def next_component(self):
        if self.sequence >= 255:
            raise RuntimeError('Session address space exhausted')
        self.sequence += 1
        return 0x8000 | self.slot << 8 | self.sequence


@dataclass(frozen=True)
class Request:
    component: int
    wall_fence_us: int
    steady_dispatch_us: int
    deadline_us: int


def ack_disposition(request, ack, writer, previous_ack_us):
    if not writer or ack['writer'] != writer:
        return 'source_mismatch'
    if ((ack['command'], ack['system'], ack['component']) != (PREFLIGHT, SYSTEM, request.component)
            or ack['external']):
        return 'address_or_command_mismatch'
    if not request.steady_dispatch_us <= ack['steady_us'] < request.deadline_us:
        return 'deadline'
    if abs((ack['wall_us'] - request.wall_fence_us) -
           (ack['steady_us'] - request.steady_dispatch_us)) > 50_000:
        return 'clock_discontinuity'
    if not max(request.wall_fence_us, previous_ack_us) < ack['source_us'] <= ack['wall_us']:
        return 'timestamp_fence'
    if ack['result'] != 0:
        return 'nonaccepted_ack'
    return 'accepted'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if (sys.platform != 'linux' or {name for _, name in socket.if_nameindex()} != {'lo'}
            or os.environ.get('ROS_LOCALHOST_ONLY') != '1' or os.environ.get('ROS_DOMAIN_ID') != DOMAIN):
        parser.error('Expected an offline Linux loopback namespace and the dedicated fixture domain')

    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from px4_msgs.msg import VehicleCommand, VehicleCommandAck, VehicleStatus

    command_topic = '/fmu/in/vehicle_command'
    ack_topic = '/fmu/out/vehicle_command_ack_v1'
    status_topic = '/fmu/out/vehicle_status_v4'
    session = EchoSession(uuid4())
    # One allocation for the lifetime of this disposable container. Restarting
    # the probe in the same DDS namespace could reuse a native return address.
    with Path('/tmp/native-ack-echo-session').open('x') as marker:
        marker.write(str(session.identity)+'\n')
    trials = []
    report = dict(session=str(session.identity), domain=int(DOMAIN), slot=session.slot, trials=trials)
    with args.output.open('x') as output:
        rclpy.init()
        node = rclpy.create_node('native_preflight_return_address_probe')
        ack_rows, statuses = [], []
        try:
            def unique_writer(topic):
                writers = node.get_publishers_info_by_topic(topic)
                return bytes(writers[0].endpoint_gid).hex() if len(writers) == 1 else None

            def unique_reader(topic):
                readers = node.get_subscriptions_info_by_topic(topic)
                return bytes(readers[0].endpoint_gid).hex() if len(readers) == 1 else None

            def route():
                return (unique_reader(command_topic), unique_writer(ack_topic), unique_writer(status_topic))

            def record_ack(msg):
                ack_rows.append(dict(command=msg.command, result=msg.result, system=msg.target_system,
                                     component=msg.target_component, external=msg.from_external,
                                     source_us=msg.timestamp, wall_us=time.time_ns()//1000,
                                     steady_us=time.monotonic_ns()//1000, writer=unique_writer(ack_topic)))

            def record_status(msg):
                if (msg.system_id, msg.component_id) == (SYSTEM, 1):
                    statuses.append(dict(source_us=msg.timestamp, wall_us=time.time_ns()//1000,
                                         writer=unique_writer(status_topic), arming=msg.arming_state,
                                         preflight=msg.pre_flight_checks_pass))

            pub = node.create_publisher(VehicleCommand, command_topic, qos_profile_sensor_data)
            node.create_subscription(VehicleCommandAck, ack_topic, record_ack, qos_profile_sensor_data)
            node.create_subscription(VehicleStatus, status_topic, record_status, qos_profile_sensor_data)

            def wait_until(predicate, deadline):
                while time.monotonic_ns()//1000 < deadline:
                    if predicate():
                        return True
                    rclpy.spin_once(node, timeout_sec=.01)
                return False

            def fresh_status_after(after_us=0, require_preflight=False):
                if not statuses:
                    return False
                status = statuses[-1]
                return (bool(status['writer']) and status['writer'] == unique_writer(status_topic)
                        and status['arming'] == VehicleStatus.ARMING_STATE_DISARMED
                        and after_us < status['source_us'] <= status['wall_us']
                        and 0 <= time.time_ns()//1000-status['source_us'] < 500_000
                        and (status['preflight'] or not require_preflight))

            if not wait_until(lambda: pub.get_subscription_count() == 1
                              and unique_writer(ack_topic) and fresh_status_after(),
                              time.monotonic_ns()//1000+60_000_000):
                raise RuntimeError('No unique simulator command consumer and fresh disarmed PX4 status')

            session_route = route()
            if None in session_route:
                raise RuntimeError('Could not establish a unique native DDS route')
            writer = session_route[1]
            report['session_route'] = session_route
            previous_ack_us = 0
            previous_echo = None
            for _ in range(2):
                if not fresh_status_after() or route() != session_route or not unique_writer(command_topic):
                    raise RuntimeError('Disarmed simulator state or unique session route lost')
                dispatch_us = time.monotonic_ns()//1000
                req = Request(session.next_component(), time.time_ns()//1000, dispatch_us, dispatch_us+2_000_000)
                command = VehicleCommand(timestamp=req.wall_fence_us, command=PREFLIGHT, target_system=SYSTEM,
                                         target_component=1, source_system=SYSTEM,
                                         source_component=req.component, from_external=True)
                first = len(ack_rows)
                pub.publish(command)
                # Collect the full bounded window to reject a duplicate native echo.
                wait_until(lambda: False, req.deadline_us)
                responses = ack_rows[first:]
                echoes = [ack for ack in responses if ((ack['command'], ack['system'], ack['component']) ==
                          (PREFLIGHT, SYSTEM, req.component) and ack['writer'] == writer and not ack['external'])]
                classification = [ack_disposition(req, ack, writer, previous_ack_us) for ack in responses]
                accepted = (route() == session_route and len(echoes) == 1
                            and classification.count('accepted') == 1)
                confirmed = False
                if accepted:
                    previous_ack_us = echoes[0]['source_us']
                    confirmed = wait_until(lambda: route() == session_route
                                           and fresh_status_after(previous_ack_us, require_preflight=True),
                                           echoes[0]['steady_us']+3_000_000)
                # Replay the prior observed response only inside the matcher.
                replay = (ack_disposition(req, previous_echo, writer, previous_ack_us)
                          if previous_echo is not None else None)
                trials.append(dict(request=vars(req), writer=writer, responses=responses,
                                   dispositions=classification, native_echo_count=len(echoes),
                                   fresh_state_confirmed=confirmed, replay_disposition=replay,
                                   confirming_status=statuses[-1] if statuses else None))
                previous_echo = echoes[0] if len(echoes) == 1 else None
        except Exception as error:
            report['error'] = str(error)
        finally:
            report['native_echo_verified'] = (len(trials) == 2
                and all(t['native_echo_count'] == 1 for t in trials)
                and trials[1]['replay_disposition'] == 'address_or_command_mismatch')
            report['transaction_checks_passed'] = report['native_echo_verified'] and all(
                t['fresh_state_confirmed'] for t in trials)
            report['status_observations'] = statuses
            node.destroy_node()
            rclpy.shutdown()
            json.dump(report, output, indent=2)
            output.write('\n')
    return int(not report['transaction_checks_passed'])


if __name__ == '__main__':
    raise SystemExit(main())
