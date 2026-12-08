"""Bounded live read-only checks. This program never calls a flight service."""
import math
import sys
import time
import xml.etree.ElementTree as ET
from collections import deque

from schema import check_profile


LEGACY_TRANSPORT_TOPICS = {
    'vehicle_status': 'VehicleStatus',
    'vehicle_attitude': 'VehicleAttitude',
    'vehicle_local_position': 'VehicleLocalPosition',
    'sensor_combined': 'SensorCombined',
}


def verify_transport_xml(path):
    root = ET.parse(path).getroot()
    namespace = '{http://www.eprosima.com/XMLSchemas/fastRTPS_Profiles}'
    if any(not element.tag.startswith(namespace) for element in root.iter()):
        raise ValueError('Missing Fast DDS XML namespace')
    for element in root.iter():
        element.tag = element.tag.removeprefix(namespace)
    if (root.tag != 'profiles'
            or [child.tag for child in root] != ['transport_descriptors', 'participant']):
        raise ValueError('Expected a transport and a default participant')
    descriptor, participant = root
    if (len(descriptor) != 1 or descriptor[0].tag != 'transport_descriptor'
            or [child.tag for child in descriptor[0]] != ['transport_id', 'type']
            or descriptor[0].findtext('type') != 'UDPv4'
            or participant.get('is_default_profile') != 'true'
            or not participant.get('profile_name')
            or [child.tag for child in participant] != ['rtps']
            or [child.tag for child in participant[0]] != ['userTransports', 'useBuiltinTransports']
            or [child.tag for child in participant[0][0]] != ['transport_id']
            or participant.findtext('rtps/useBuiltinTransports') != 'false'
            or not descriptor[0].findtext('transport_id')
            or participant.findtext('rtps/userTransports/transport_id')
            != descriptor[0].findtext('transport_id')):
        raise ValueError('Expected exactly one referenced UDPv4 transport with builtins disabled')


def delivered_samples(writers, timestamps):
    return writers == 1 and len(timestamps) == 2 and 0 < timestamps[0] < timestamps[1]


def subscribe_transport(node, qos):
    from px4_msgs import msg
    received = {f'/fmu/out/{name}': deque(maxlen=2) for name in LEGACY_TRANSPORT_TOPICS}

    def observe(samples):
        def callback(message):
            timestamp = message.timestamp
            if timestamp > 0 and (not samples or timestamp > samples[-1][1]):
                samples.append((time.monotonic(), timestamp))
        return callback

    for name, schema in LEGACY_TRANSPORT_TOPICS.items():
        topic = f'/fmu/out/{name}'
        node.create_subscription(getattr(msg, schema), topic, observe(received[topic]), qos)
    return received


def check_transport(node, received, check):
    cutoff = time.monotonic() - 3
    for topic, samples in received.items():
        writers = node.count_publishers(topic)
        timestamps = [timestamp for arrival, timestamp in samples if arrival >= cutoff]
        check(f'{topic} delivery (discovered writers={writers}, recent advancing samples={len(timestamps)})',
              delivered_samples(writers, timestamps))


def legacy_unavailable_unknown(drone):
    return bool(drone) and all(
        not d.battery_fresh and math.isnan(d.battery_remaining)
        and not d.land_detected_fresh and not d.landed and not d.ready_to_arm
        and not d.command_pending
        and (d.gps_fresh or not d.gps_valid)
        and (d.local_position_fresh or not d.position_valid)
        for d in drone)


def telemetry_advancing(samples, profile='modern_px4'):
    check_profile(profile)
    fields = ('status', 'local_position', 'odometry', 'gps', 'failsafe_flags')
    if profile == 'modern_px4':
        fields += ('land_detected', 'battery')
    if len(samples) < 2:
        return False
    first, last = samples[0], samples[-1]
    return (first.last_update_time != last.last_update_time
            and all(getattr(last, field + '_fresh') for field in fields))


def main(mode, profile):
    check_profile(profile)
    import rclpy
    from rcl_interfaces.srv import GetParameters
    from rclpy.qos import qos_profile_sensor_data
    from px4_interface_node.msg import DroneState
    from safety_monitor.msg import SafetyStatus
    from state_machine_manager.msg import MissionState

    rclpy.init(args=[])
    node = rclpy.create_node('cm5_verifier', enable_rosout=False, start_parameter_services=False)
    received = {}

    def observe(topic):
        def callback(message):
            samples = received.setdefault(topic, [])
            samples.append((time.monotonic(), message))
        return callback

    transport = (subscribe_transport(node, qos_profile_sensor_data)
                 if profile == 'legacy_1_14_passive' and mode in ('samples', 'transport', 'hardware') else {})
    topics = {'/drone/state': DroneState, '/drone/safety_status': SafetyStatus,
              '/drone/mission_state': MissionState}
    if mode == 'samples':
        topics = {}
    for topic, schema in topics.items():
        node.create_subscription(schema, topic, observe(topic), qos_profile_sensor_data)
    settings = {'px4_interface_node': ['read_only', 'compatibility_profile'],
                'state_machine_manager': ['monitor_only']}
    if mode == 'samples':
        settings = {}
    clients = {name: node.create_client(GetParameters, f'/{name}/get_parameters')
               for name in settings}
    futures = {}
    failures = 0

    def check(label, passed):
        nonlocal failures
        print(f'{"PASS" if passed else "FAIL"} {label}', flush=True)
        failures += not passed

    try:
        deadline = time.monotonic() + (12 if transport else 8)
        while time.monotonic() < deadline:
            for name, client in clients.items():
                if name not in futures and client.service_is_ready():
                    futures[name] = client.call_async(GetParameters.Request(names=settings[name]))
            rclpy.spin_once(node, timeout_sec=0.15)

        check_transport(node, transport, check)
        if mode == 'samples':
            return int(bool(failures))

        recent = {topic: [sample for stamp, sample in received.get(topic, [])
                          if time.monotonic() - stamp < 1.0] for topic in topics}
        for topic, samples in recent.items():
            check(f'{topic} streaming', len(samples) >= 2 and node.count_publishers(topic) == 1)
        mission = recent['/drone/mission_state']
        check('mission idle in STANDBY with feedback disabled',
              bool(mission) and all(m.current_state == m.STANDBY and not m.mission_active
                                    and not m.stage_feedback_enabled for m in mission))
        for name, names in settings.items():
            future = futures.get(name)
            result = future.result() if future and future.done() and not future.exception() else None
            check(f'{name}.{names[0]}', bool(result and result.values and result.values[0].bool_value))
            if name == 'px4_interface_node':
                check('runtime compatibility profile matches verified release',
                      bool(result and len(result.values) == 2 and result.values[1].string_value == profile))
        outbound = [topic for topic, _ in node.get_topic_names_and_types()
                    if topic.startswith('/fmu/in/') and node.count_publishers(topic)]
        check('no FMU input publishers', not outbound)
        if profile == 'legacy_1_14_passive':
            check('unavailable telemetry stays unknown', legacy_unavailable_unknown(recent['/drone/state']))
            safety = recent['/drone/safety_status']
            check('legacy safety permissions remain blocked', bool(safety) and all(
                not state.launch_permitted and not state.autonomous_flight_permitted
                and not state.visual_landing_permitted for state in safety))
        if mode == 'transport':
            drone = recent['/drone/state']
            check('observed disarmed', bool(drone) and drone[-1].status_fresh and not drone[-1].armed)
            print('SKIP full profile freshness and landing confirmation (transport validation)')
        elif mode in ('sitl', 'hardware'):
            drone = recent['/drone/state']
            check('fresh, advancing PX4 telemetry on required profile streams', telemetry_advancing(drone, profile))
            if profile == 'legacy_1_14_passive':
                check('observed disarmed', bool(drone) and drone[-1].status_fresh and not drone[-1].armed)
                print('SKIP landed/airborne confirmation: no legacy landing publication; physical state unknown')
            else:
                check('observed disarmed and landed', bool(drone) and drone[-1].status_fresh
                      and drone[-1].land_detected_fresh and not drone[-1].armed and drone[-1].landed)
        else:
            print('SKIP PX4 telemetry and physical state (passive startup check)')
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return int(bool(failures))


if __name__ == '__main__':
    if sys.argv[1] == 'config':
        try:
            verify_transport_xml(sys.argv[2])
        except (OSError, ET.ParseError, ValueError) as error:
            sys.exit(f'FAIL Fast DDS profile: {error}')
    else:
        sys.exit(main(sys.argv[1], sys.argv[2]))
