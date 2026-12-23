"""Validate explicit PX4 contracts and the firmware inputs used by the compiler."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

DDS_TOPICS = 'src/modules/uxrce_dds_client/dds_topics.yaml'
LEGACY_COMMIT = '4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c'
H743_PROFILE = 'h743_v2_px4_1_18_passive'
H743_COMMIT = '935addf1d6bec6e955b155494a52e7eb4b750eb3'
H743_MSGS_COMMIT = 'df266a085bee25557883dd387efcaee2d837f39c'
H743_INPUTS = ('boards/corvon/743v2/default.px4board',
               'boards/corvon/743v2/firmware.prototype',
               'boards/corvon/743v2/init/rc.board_defaults',
               'src/modules/uxrce_dds_client/Kconfig',
               'src/modules/uxrce_dds_client/CMakeLists.txt')
NXT_PROFILE = 'nxt_dual_px4_1_18_passive'
PINNED_STABLE_PROFILES = (H743_PROFILE, NXT_PROFILE)
PROFILES = ('modern_px4', 'legacy_1_14_passive', *PINNED_STABLE_PROFILES)
UNAVAILABLE = {
    '/fmu/out/battery_status': 'px4_msgs::msg::BatteryStatus',
    '/fmu/out/vehicle_land_detected': 'px4_msgs::msg::VehicleLandDetected',
    '/fmu/out/vehicle_command_ack': 'px4_msgs::msg::VehicleCommandAck',
}
PRIMITIVES = set('bool byte char float32 float64 int8 uint8 int16 uint16 int32 uint32 int64 uint64 string'.split())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_profile(profile, revision=None):
    if profile not in PROFILES:
        raise ValueError(f'Unknown compatibility profile: {profile}')
    if revision is not None:
        if not re.fullmatch(r'[0-9a-f]{40}', revision):
            raise ValueError('PX4 revision must be the full lowercase firmware commit SHA')
        if profile == 'legacy_1_14_passive' and revision != LEGACY_COMMIT:
            raise ValueError(f'legacy_1_14_passive requires exact firmware commit {LEGACY_COMMIT}')
        if profile in PINNED_STABLE_PROFILES and revision != H743_COMMIT:
            raise ValueError(f'{profile} requires exact firmware commit {H743_COMMIT}')


def h743_contract():
    return stable_contract(H743_PROFILE)


def stable_contract(profile):
    check_profile(profile)
    if profile not in PINNED_STABLE_PROFILES:
        raise ValueError('A pinned stable passive profile is required')
    filename = ('nxt_dual_1_18_contract.json' if profile == NXT_PROFILE
                else 'h743_v2_1_18_contract.json')
    return json.loads(Path(__file__).with_name(filename).read_text())


def board_inputs(profile):
    return tuple(path for path in stable_contract(profile)['firmware_inputs']
                 if not path.startswith(('msg/', 'srv/')) and path != DDS_TOPICS)


def check_transport(profile, client_major, use_dds_v3, agent_version, agent_commit,
                    ros_distro, fastdds_version, fastcdr_version):
    """Validate explicit build identities, not the presence of a reachable controller."""
    check_profile(profile)
    if profile not in PINNED_STABLE_PROFILES:
        raise ValueError('Pinned transport validation requires a stable passive profile')
    expected = stable_contract(profile)['dds']
    if (client_major != expected['client_major'] or use_dds_v3 != expected['use_dds_v3'] or
            agent_version != expected['agent_version'] or agent_commit != expected['agent_commit'] or
            ros_distro != expected['ros_distro'] or
            not re.fullmatch(r'2\.6\.\d+(?:[-+].*)?', fastdds_version) or
            not re.fullmatch(r'1\.\d+\.\d+(?:[-+].*)?', fastcdr_version)):
        raise ValueError(f'Incompatible DDS client/Agent/ROS/Fast DDS combination for {profile}')


def check_messages(checkout, revision, profile):
    check_profile(profile)
    if profile not in PINNED_STABLE_PROFILES or revision != H743_MSGS_COMMIT:
        raise ValueError(f'{profile} requires exact px4_msgs revision {H743_MSGS_COMMIT}')
    # Archive the selected commit, never a possibly modified working tree.
    actual = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse',
                                      f'{revision}^{{commit}}'], text=True).strip()
    if actual != revision:
        raise ValueError('px4_msgs revision must identify a commit')
    with tempfile.TemporaryDirectory() as directory:
        archive = subprocess.check_output(['git', '-C', str(checkout), 'archive', revision, 'msg', 'srv'])
        subprocess.run(['tar', '-xf', '-', '-C', directory], input=archive, check=True)
        if schema_hashes(Path(directory)) != stable_contract(profile)['px4_msgs_schemas']:
            raise ValueError('px4_msgs schemas differ from the pinned release')
    print(f'px4_msgs {revision}: exact release schemas verified')


def check_message_schemas(directory, profile):
    check_profile(profile)
    if profile == 'legacy_1_14_passive':
        trusted = json.loads(Path(__file__).with_name('legacy_contract.json').read_text())
        expected = {path: value for path, value in trusted['firmware_inputs'].items()
                    if path.endswith(('.msg', '.srv'))}
    elif profile in PINNED_STABLE_PROFILES:
        expected = stable_contract(profile)['px4_msgs_schemas']
    else:
        raise ValueError('Exact message-schema validation requires a pinned passive profile')
    if schema_hashes(directory) != expected:
        raise ValueError(f'Installed px4_msgs schemas differ from the pinned {profile} release')


def message_delta(legacy, current, all_interfaces=False):
    """Compare declarations from verified inputs; do not infer semantic renames."""
    trusted = json.loads(Path(__file__).with_name('legacy_contract.json').read_text())
    expected = {p: value for p, value in trusted['firmware_inputs'].items() if p.endswith('.msg')}
    if schema_hashes(legacy) != expected:
        raise ValueError('Message comparison requires the exact legacy schemas')
    check_message_schemas(current, H743_PROFILE)
    names = ('VehicleStatus', 'VehicleLocalPosition', 'VehicleOdometry', 'SensorGps',
             'FailsafeFlags', 'BatteryStatus', 'VehicleLandDetected', 'VehicleCommandAck', 'VehicleCommand')
    if all_interfaces:
        names += ('VehicleGlobalPosition', 'VehicleAttitude', 'SensorCombined',
                  'OffboardControlMode', 'TrajectorySetpoint')

    def compare(old, new):
        return dict(added={k: new[k] for k in new.keys() - old.keys()},
                    removed={k: old[k] for k in old.keys() - new.keys()},
                    changed={k: dict(legacy=old[k], h743=new[k])
                             for k in old.keys() & new.keys() if old[k] != new[k]})

    messages = {}
    for name in names:
        old_fields, old_constants = declarations(legacy / 'msg' / (name + '.msg'))
        new_fields, new_constants = declarations(current / 'msg' / (name + '.msg'))
        messages[name] = dict(fields=compare(old_fields, new_fields), constants=compare(old_constants, new_constants))
    return dict(legacy_commit=LEGACY_COMMIT, h743_commit=H743_COMMIT, messages=messages)


def check_agent_build(prefix):
    record = json.loads((prefix / 'agent-build.json').read_text())
    expected = h743_contract()['dds']  # Identical transport for both v1.18 boards.
    if (record.get('agent_version') != expected['agent_version'] or
            record.get('agent_commit') != expected['agent_commit'] or
            record.get('binary_sha256') != digest(prefix / 'bin/MicroXRCEAgent') or
            record.get('system_fastdds') is not True or record.get('system_fastcdr') is not True):
        raise ValueError('Agent binary/build provenance differs from the stable transport contract')
    return record


def check_firmware_asset(path, profile):
    check_profile(profile)
    if profile not in PINNED_STABLE_PROFILES:
        raise ValueError('Firmware asset validation requires a pinned stable passive profile')
    trusted = stable_contract(profile)
    if digest(path) != trusted['firmware_asset']['sha256']:
        raise ValueError(f'Firmware asset checksum differs from the official {profile} release')
    identity = json.loads(path.read_text())
    if (identity.get('board_id') != trusted['board_id'] or
            identity.get('git_hash') != H743_COMMIT or identity.get('git_identity') != 'v1.18.0'):
        raise ValueError(f'Firmware asset identity differs from the {profile} release')
    print(f'Official {profile} firmware asset checksum, board ID and release commit verified (offline)')


def check_host_transport(prefix, profile):
    record = check_agent_build(prefix)
    versions = [subprocess.check_output(['dpkg-query', '-W', '-f=${Version}', package],
                                        text=True).strip()
                for package in ('ros-humble-fastrtps', 'ros-humble-fastcdr')]
    check_transport(profile, 2, False, record['agent_version'], record['agent_commit'],
                    os.environ.get('ROS_DISTRO', ''), *versions)
    # The installer builds against /opt/ros/humble; refuse missing or redirected
    # DDS libraries even when dpkg reports a compatible package is installed.
    linked = subprocess.check_output(['ldd', str(prefix / 'bin/MicroXRCEAgent')], text=True)
    if 'not found' in linked:
        raise ValueError('Agent shared library dependency is missing')
    for library in ('libfastrtps.so', 'libfastcdr.so'):
        line = next((line for line in linked.splitlines() if library in line), '')
        if not re.search(r'=> /opt/ros/humble/lib/' + re.escape(library) + r'[.\d]*\s', line):
            raise ValueError(f'Agent must use Humble system {library}')
    print(f'{profile} host transport: pinned Agent binary and Humble DDS libraries verified')


def required_publications(profile, staged):
    check_profile(profile)
    expected = {
        'vehicle_status': ('VehicleStatus', 4),
        'vehicle_local_position': ('VehicleLocalPosition', 1),
        'vehicle_odometry': ('VehicleOdometry', 0),
        'failsafe_flags': ('FailsafeFlags', 0),
    }
    if profile == 'legacy_1_14_passive':
        expected = {topic: (name, 0) for topic, (name, _) in expected.items()}
        expected['vehicle_gps_position'] = ('SensorGps', 0)
    else:
        expected.update(vehicle_land_detected=('VehicleLandDetected', 0),
                        battery_status=('BatteryStatus', 1))
        gnss = ('vehicle_gps_position', 'SensorGps') if (staged / 'msg/SensorGps.msg').exists() else (
            'vehicle_gnss', 'VehicleGnss')
        expected[gnss[0]] = (gnss[1], 0)
        if profile in PINNED_STABLE_PROFILES:
            expected['vehicle_command_ack'] = ('VehicleCommandAck', 1)
    return {f'/fmu/out/{topic}': (name, version) for topic, (name, version) in expected.items()}


def publication_map(publications):
    if not isinstance(publications, list):
        raise ValueError('DDS publications must be a list')
    topics = {}
    for entry in publications:
        if not isinstance(entry, dict) or not isinstance(entry.get('topic'), str) or not isinstance(entry.get('type'), str):
            raise ValueError('Invalid DDS publication entry')
        if entry['topic'] in topics:
            raise ValueError(f'Duplicate DDS publication {entry["topic"]}')
        topics[entry['topic']] = entry['type']
    return topics


def declarations(path):
    """Parse fields/constants only; never generate or rewrite message definitions."""
    fields, constants = {}, {}
    for raw in path.read_text().splitlines():
        line = raw.split('#', 1)[0].strip()
        match = re.fullmatch(r'(\w+(?:\[\d*\])?)\s+(\w+)\s*(?:=\s*(.+))?', line)
        if match:
            kind, name, value = match.groups()
            if value is None:
                fields[name] = kind
            else:
                constants[name] = (kind, value.strip())
    return fields, constants


def validate_topics(publications, staged, profile='modern_px4'):
    topics = publication_map(publications)
    versions = {}
    for topic, (name, required_version) in required_publications(profile, staged).items():
        if topics.get(topic) != f'px4_msgs::msg::{name}':
            raise ValueError(f'Missing or incompatible DDS publication {topic} ({name})')
        _, constants = declarations(staged / 'msg' / f'{name}.msg')
        if 'MESSAGE_VERSION' in constants and constants['MESSAGE_VERSION'][0] != 'uint32':
            raise ValueError(f'{name} MESSAGE_VERSION must be uint32')
        version = int(constants['MESSAGE_VERSION'][1]) if 'MESSAGE_VERSION' in constants else 0
        if version != required_version:
            raise ValueError(f'{name} DDS schema version {version}, expected {required_version}')
        # Keep absence distinct from an explicit v0 declaration in the manifest.
        versions[name] = version if 'MESSAGE_VERSION' in constants else None
    if profile == 'legacy_1_14_passive':
        for topic, kind in topics.items():
            if topic in UNAVAILABLE or kind in UNAVAILABLE.values():
                raise ValueError(f'Unexpected legacy publication {topic}; passive contract changed')
    return versions


def validate_fields(staged, profile):
    """Fields and constants referenced by the interface, including unpublished types."""
    legacy = profile == 'legacy_1_14_passive'
    required = {
        'VehicleStatus': dict(timestamp='uint64', arming_state='uint8', nav_state='uint8',
            nav_state_user_intention='uint8', failsafe='bool', pre_flight_checks_pass='bool',
            gcs_connection_lost='bool', safety_off='bool', calibration_enabled='bool',
            system_id='uint8', component_id='uint8'),
        'VehicleLocalPosition': dict(timestamp='uint64', xy_valid='bool', z_valid='bool',
            v_xy_valid='bool', v_z_valid='bool', **{n: 'float32' for n in ('x','y','z','vx','vy','vz')}),
        'VehicleOdometry': {'timestamp': 'uint64'},
        'BatteryStatus': dict(timestamp='uint64', connected='bool', remaining='float32',
            warning='uint8', faults='uint16', is_powering_off='bool'),
        'VehicleLandDetected': dict(timestamp='uint64', landed='bool'),
        'VehicleCommandAck': dict(timestamp='uint64', command='uint32', result='uint8',
            result_param1='uint8', result_param2='int32', target_system='uint8',
            target_component='uint8' if legacy else 'uint16', from_external='bool'),
        'VehicleCommand': dict(timestamp='uint64', command='uint32', param1='float32',
            param2='float32', param3='float32', target_system='uint8',
            target_component='uint8', source_system='uint8',
            source_component='uint8' if legacy else 'uint16', confirmation='uint8', from_external='bool'),
        'FailsafeFlags': dict(timestamp='uint64', battery_warning='uint8', **{n: 'bool' for n in (
            'gcs_connection_lost', 'manual_control_signal_lost', 'offboard_control_signal_lost',
            'local_position_invalid', 'local_velocity_invalid', 'global_position_invalid',
            'home_position_invalid', 'battery_unhealthy', 'battery_low_remaining_time',
            'angular_velocity_invalid', 'attitude_invalid', 'fd_critical_failure',
            'fd_esc_arming_failure', 'fd_motor_failure', 'mission_failure',
            'primary_geofence_breached' if legacy else 'geofence_breached')}),
    }
    constants = {
        'VehicleStatus': {'ARMING_STATE_ARMED': 2, 'NAVIGATION_STATE_MANUAL': 0,
            'NAVIGATION_STATE_ALTCTL': 1, 'NAVIGATION_STATE_POSCTL': 2,
            'NAVIGATION_STATE_AUTO_MISSION': 3, 'NAVIGATION_STATE_AUTO_LOITER': 4,
            'NAVIGATION_STATE_AUTO_RTL': 5, 'NAVIGATION_STATE_OFFBOARD': 14,
            'NAVIGATION_STATE_STAB': 15, 'NAVIGATION_STATE_AUTO_TAKEOFF': 17,
            'NAVIGATION_STATE_AUTO_LAND': 18, 'NAVIGATION_STATE_AUTO_PRECLAND': 20},
        'VehicleCommand': {'VEHICLE_CMD_DO_SET_MODE': 176,
            'VEHICLE_CMD_COMPONENT_ARM_DISARM': 400, 'VEHICLE_CMD_RUN_PREARM_CHECKS': 401},
        'VehicleCommandAck': {'VEHICLE_CMD_RESULT_ACCEPTED': 0, 'VEHICLE_CMD_RESULT_IN_PROGRESS': 5},
    }
    if (staged / 'msg/SensorGps.msg').exists():
        required['SensorGps'] = dict(timestamp='uint64', fix_type='uint8', **(
            dict(lat='int32', lon='int32') if legacy else dict(latitude_deg='float64', longitude_deg='float64')))
        if not legacy:
            constants['SensorGps'] = {'FIX_TYPE_3D': 3}
    else:
        required['VehicleGnss'] = dict(timestamp='uint64', usable='bool', receiver='SensorGnss')
        required['SensorGnss'] = dict(fix_type='uint8', latitude='float64', longitude='float64')
        constants['SensorGnss'] = {'FIX_TYPE_3D': 3}
    for name, expected in required.items():
        fields, values = declarations(staged / 'msg' / f'{name}.msg')
        for field, kind in expected.items():
            if fields.get(field) != kind:
                raise ValueError(f'{name}.{field}: expected field type {kind}, got {fields.get(field)}')
        for key, value in constants.get(name, {}).items():
            if key not in values or int(values[key][1]) != value:
                raise ValueError(f'{name}.{key}: expected constant {value}')
    # Every staged schema is compiled by rosidl; check all nested message dependencies.
    dependencies = {}
    paths = sorted((staged / 'msg').glob('*.msg')) + sorted((staged / 'srv').glob('*.srv'))
    for path in paths:
        fields, _ = declarations(path)
        nested = sorted({kind.split('[', 1)[0] for kind in fields.values()} - PRIMITIVES)
        for name in nested:
            if not (staged / 'msg' / f'{name}.msg').is_file():
                raise ValueError(f'{path.name}: missing message dependency {name}')
        if nested:
            key = path.stem if path.suffix == '.msg' else path.relative_to(staged).as_posix()
            dependencies[key] = nested
    return dependencies


def schema_hashes(directory):
    return {path.relative_to(directory).as_posix(): digest(path)
            for pattern in ('msg/*.msg', 'srv/*.srv') for path in sorted(directory.glob(pattern))}


def firmware_inputs(firmware, profile='modern_px4'):
    inputs = {path.relative_to(firmware).as_posix(): digest(path)
            for pattern in ('msg/**/*.msg', 'srv/**/*.srv', DDS_TOPICS)
            for path in sorted(firmware.glob(pattern))}
    if profile in PINNED_STABLE_PROFILES:
        inputs.update({path: digest(firmware / path) for path in board_inputs(profile)})
    return inputs


def check_firmware(firmware, staged, profile, revision):
    check_profile(profile, revision)
    inputs = firmware_inputs(firmware, profile)
    if profile == 'legacy_1_14_passive':
        trusted = json.loads(Path(__file__).with_name('legacy_contract.json').read_text())
        if revision != trusted['firmware_commit'] or inputs != trusted['firmware_inputs']:
            raise ValueError('Firmware inputs differ from the exact legacy firmware contract')
    if profile in PINNED_STABLE_PROFILES and inputs != stable_contract(profile)['firmware_inputs']:
        label = 'Nxt-Dual' if profile == NXT_PROFILE else 'H743'
        raise ValueError(f'Firmware inputs differ from the exact {label} firmware contract')
    expected = {}
    for folder in (firmware / 'msg', firmware / 'msg/versioned'):
        expected.update({f'msg/{path.name}': digest(path) for path in folder.glob('*.msg')})
    expected.update({f'srv/{path.name}': digest(path) for path in (firmware / 'srv').glob('*.srv')})
    if not expected or schema_hashes(staged) != expected:
        raise ValueError('Compilation schemas differ from the selected firmware source')
    return inputs


def prepare(root, checkout, revision, profile='legacy_1_14_passive'):
    check_profile(profile, revision)
    import yaml
    if subprocess.check_output(
        ['git', '-C', checkout, 'rev-parse', f'{revision}^{{commit}}'], text=True
    ).strip() != revision:
        raise ValueError('The PX4 revision must identify a commit')
    firmware = root / 'firmware'
    firmware.mkdir()
    paths = ['msg', DDS_TOPICS]
    if profile in PINNED_STABLE_PROFILES:
        paths.extend(board_inputs(profile))
        client = subprocess.check_output(['git', '-C', checkout, 'rev-parse',
            f'{revision}:src/modules/uxrce_dds_client/Micro-XRCE-DDS-Client'], text=True).strip()
        if client != stable_contract(profile)['dds']['client_commit']:
            raise ValueError(f'DDS client Git revision differs from the {profile} contract')
    for optional in ('srv', 'LICENSE'):
        if subprocess.run(['git', '-C', checkout, 'cat-file', '-e', f'{revision}:{optional}'],
                          stderr=subprocess.DEVNULL).returncode == 0:
            paths.append(optional)
    archive = subprocess.check_output(['git', '-C', checkout, 'archive', revision, '--', *paths])
    subprocess.run(['tar', '-xf', '-', '-C', firmware], input=archive, check=True)
    here = Path(__file__).resolve().parent
    tool = here.parents[1] / 'drone_project/simulation/tools/prepare_px4_msgs.py'
    staged = root / 'px4_msgs'
    subprocess.run([sys.executable, tool, '--px4', firmware, '--template', here / 'px4_msgs',
                    '--output', staged], check=True)
    if (firmware / 'LICENSE').exists():
        (staged / 'LICENSE').write_bytes((firmware / 'LICENSE').read_bytes())
    inputs = check_firmware(firmware, staged, profile, revision)
    dds = firmware / DDS_TOPICS
    versions = validate_topics(yaml.safe_load(dds.read_text())['publications'], staged, profile)
    dependencies = validate_fields(staged, profile)
    manifest = dict(manifest_version=2, compatibility_profile=profile, firmware_commit=revision,
        dds_topics_sha256=digest(dds), telemetry_message_versions=versions,
        schemas=schema_hashes(staged), firmware_inputs=inputs, message_dependencies=dependencies,
        required_publications={topic: f'px4_msgs::msg::{name}' for topic, (name, _) in
                               required_publications(profile, staged).items()},
        unavailable_publications=UNAVAILABLE if profile == 'legacy_1_14_passive' else {})
    if profile in PINNED_STABLE_PROFILES:
        manifest['platform_contract'] = stable_contract(profile)
    (root / 'schema.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')


def verify(root, prefix, profile, revision=None):
    import yaml

    manifest = json.loads((root / 'schema.json').read_text())
    check_profile(profile, manifest['firmware_commit'])
    if manifest.get('manifest_version') != 2 or not manifest['schemas']:
        raise ValueError('Incomplete or obsolete schema manifest; rebuild with an explicit profile')
    if manifest['compatibility_profile'] != profile:
        raise ValueError('Compatibility profile differs from the manifest')
    if profile in PINNED_STABLE_PROFILES and manifest.get('platform_contract') != stable_contract(profile):
        raise ValueError(f'{profile} platform/message/transport contract differs from the reviewed pin')
    if revision is not None and revision != manifest['firmware_commit']:
        raise ValueError('Firmware commit differs from the manifest')
    if prefix.resolve() != (root / 'install').resolve():
        raise ValueError(f'px4_msgs resolved outside the requested overlay: {prefix}')
    marker = prefix / 'share/px4_interface_node/compatibility_profile'
    if marker.read_text().strip() != profile:
        raise ValueError('Compiled interface compatibility profile differs from the manifest')
    installed = prefix / 'share/px4_msgs'
    if schema_hashes(installed) != manifest['schemas']:
        raise ValueError('Installed px4_msgs differ from the pinned firmware manifest')
    firmware = root / 'firmware'
    inputs = check_firmware(firmware, root / 'px4_msgs', profile, manifest['firmware_commit'])
    if inputs != manifest['firmware_inputs']:
        raise ValueError('Firmware inputs differ from the pinned firmware manifest')
    dds = firmware / DDS_TOPICS
    if digest(dds) != manifest['dds_topics_sha256']:
        raise ValueError('DDS topic mapping differs from the pinned firmware manifest')
    versions = validate_topics(yaml.safe_load(dds.read_text())['publications'], installed, profile)
    publications = {topic: f'px4_msgs::msg::{name}' for topic, (name, _) in
                    required_publications(profile, installed).items()}
    unavailable = UNAVAILABLE if profile == 'legacy_1_14_passive' else {}
    if (versions != manifest['telemetry_message_versions'] or
            publications != manifest['required_publications'] or
            unavailable != manifest['unavailable_publications'] or
            validate_fields(installed, profile) != manifest['message_dependencies']):
        raise ValueError('Installed telemetry contract differs from the manifest')
    print(f"PX4 {manifest['firmware_commit']}, profile={profile}, {len(manifest['schemas'])} verified schemas")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('root', type=Path)
    prep.add_argument('checkout')
    prep.add_argument('revision')
    prep.add_argument('--profile', choices=PROFILES, default='legacy_1_14_passive',
                      help='Firmware contract (default: legacy_1_14_passive)')
    check = sub.add_parser('verify')
    check.add_argument('root', type=Path)
    check.add_argument('prefix', type=Path)
    check.add_argument('--profile', choices=PROFILES, required=True)
    check.add_argument('--firmware-commit')
    messages = sub.add_parser('check-messages')
    messages.add_argument('checkout')
    messages.add_argument('revision')
    messages.add_argument('--profile', choices=PROFILES, required=True)
    transport = sub.add_parser('check-transport')
    transport.add_argument('--profile', choices=PROFILES, required=True)
    transport.add_argument('--client-major', type=int, required=True)
    transport.add_argument('--use-dds-v3', action='store_true')
    for flag in ('agent-version', 'agent-commit', 'ros-distro', 'fastdds-version', 'fastcdr-version'):
        transport.add_argument('--' + flag, required=True)
    host = sub.add_parser('check-host-transport')
    host.add_argument('--profile', choices=PROFILES, required=True)
    host.add_argument('--agent-prefix', type=Path, required=True)
    identity = sub.add_parser('check-profile')
    identity.add_argument('profile', choices=PROFILES)
    identity.add_argument('revision')
    asset = sub.add_parser('check-firmware-asset')
    asset.add_argument('path', type=Path)
    asset.add_argument('--profile', choices=PROFILES, required=True)
    schemas = sub.add_parser('check-message-schemas')
    schemas.add_argument('directory', type=Path)
    schemas.add_argument('--profile', choices=PROFILES, required=True)
    delta = sub.add_parser('message-delta')
    delta.add_argument('legacy', type=Path)
    delta.add_argument('current', type=Path)
    delta.add_argument('output', type=Path)
    delta.add_argument('--all-interfaces', action='store_true')
    args = parser.parse_args()
    try:
        if args.mode == 'prepare':
            prepare(args.root, args.checkout, args.revision, args.profile)
        elif args.mode == 'verify':
            verify(args.root, args.prefix, args.profile, args.firmware_commit)
        elif args.mode == 'check-messages':
            check_messages(args.checkout, args.revision, args.profile)
        elif args.mode == 'check-profile':
            check_profile(args.profile, args.revision)
        elif args.mode == 'check-host-transport':
            check_host_transport(args.agent_prefix, args.profile)
        elif args.mode == 'check-firmware-asset':
            check_firmware_asset(args.path, args.profile)
        elif args.mode == 'check-message-schemas':
            check_message_schemas(args.directory, args.profile)
        elif args.mode == 'message-delta':
            args.output.write_text(json.dumps(message_delta(args.legacy, args.current, args.all_interfaces), indent=2, sort_keys=True) + '\n')
        else:
            check_transport(args.profile, args.client_major, args.use_dds_v3, args.agent_version,
                            args.agent_commit, args.ros_distro, args.fastdds_version, args.fastcdr_version)
            print(f'{args.profile} DDS build identities match the pinned compatibility matrix')
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f'PX4 schema check failed: {exc}')
