#!/usr/bin/env python3
"""Observe disarmed stock SITL only. No command publishers or mission services."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
import time

from baseline_env import MANIFEST, command, digest, inspect
from probe_clock import summarize
from run_stack import clean_exit, signal_child


def simulation_environment(px4, inherited):
    if not inherited.get('GZ_PARTITION'):
        raise RuntimeError('Set a unique GZ_PARTITION before starting this observer')
    env = {k:v for k,v in inherited.items() if not k.startswith(('PX4_', 'GZ_', 'IGN_'))}
    env.update(ROS_LOCALHOST_ONLY='1', PX4_SYS_AUTOSTART='4001', PX4_SIM_MODEL='gz_x500',
               PX4_GZ_WORLD='default', PX4_GZ_NO_FOLLOW='1', HEADLESS='1', GZ_IP='127.0.0.1',
               PX4_GZ_STANDALONE='1', GZ_PARTITION=inherited['GZ_PARTITION'],
               PX4_PARAM_UXRCE_DDS_DOM_ID=inherited['ROS_DOMAIN_ID'], PX4_PARAM_UXRCE_DDS_PTCFG='1',
               PX4_GZ_MODELS=str(px4/'Tools/simulation/gz/models'),
               PX4_GZ_WORLDS=str(px4/'Tools/simulation/gz/worlds'))
    env['GZ_SIM_RESOURCE_PATH'] = env['PX4_GZ_MODELS']+':'+env['PX4_GZ_WORLDS']
    env['GZ_SIM_SYSTEM_PLUGIN_PATH'] = str(px4/'build/px4_sitl_default/src/modules/simulation/gz_plugins')
    # Stock worlds omit sensor-system declarations. Never fall back to ~/.gz.
    env['GZ_SIM_SERVER_CONFIG_PATH'] = str(px4/'src/modules/simulation/gz_bridge/server.config')
    return env


def validate_stream(rows, end_ns, maximum_age_s=2.0):
    """Translated PX4 time is checked against receipt wall time, not Gazebo time."""
    if len(rows) < 10:
        return False
    if any(type(r.get(k)) is not int for r in rows for k in
           ('timestamp_us', 'wall_ns', 'monotonic_ns', 'publishers')):
        return False
    stamps = [r['timestamp_us'] for r in rows]
    ages = [(r['wall_ns']-r['timestamp_us']*1000)/1e9 for r in rows]
    gaps = [(b['monotonic_ns']-a['monotonic_ns'])/1e9 for a,b in zip(rows, rows[1:])]
    return (all(s > 0 for s in stamps) and all(b > a for a,b in zip(stamps, stamps[1:]))
            and all(0 <= age <= maximum_age_s for age in ages)
            and all(r['publishers'] == 1 for r in rows)
            and all(0 < gap <= maximum_age_s for gap in gaps)
            and 0 <= (end_ns-rows[-1]['monotonic_ns'])/1e9 <= maximum_age_s)


def validate_gazebo_clock(rows, end_ns):
    sim = [row['sim_ns'] for row in rows]
    gaps = [(b['receipt_monotonic_ns']-a['receipt_monotonic_ns'])/1e9 for a,b in zip(rows, rows[1:])]
    return bool(len(sim) >= 10 and sim[-1] > sim[0]
                and all(b >= a for a,b in zip(sim, sim[1:]))
                and all(0 < gap <= 2 for gap in gaps)
                and 0 <= (end_ns-rows[-1]['receipt_monotonic_ns'])/1e9 <= 2)


def schema_topic(px4, prefix, name, base):
    """Reject a foreign overlay before deserializing; topics follow firmware version."""
    source = px4/'msg/versioned'/name
    if not source.is_file():
        source = px4/'msg'/name
    if digest(source) != digest(prefix/'share/px4_msgs/msg'/name):
        raise RuntimeError('Installed telemetry schema differs from firmware: '+name)
    match = re.search(r'^uint32 MESSAGE_VERSION = (\d+)', source.read_text(), re.M)
    return base + ('_v'+match[1] if match and int(match[1]) else '')


def loopback_only():
    links = json.loads(command(['ip', '-j', 'link', 'show']))
    if {link['ifname'] for link in links} != {'lo'}:
        raise RuntimeError('Use a separate network namespace with only loopback; no physical endpoints')
    if not any('UP' in link['flags'] for link in links):
        raise RuntimeError('Namespace loopback must be up')
    if subprocess.run(['pgrep', '-x', 'px4'], capture_output=True).returncode == 0:
        raise RuntimeError('Another PX4 process is running')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, choices=json.loads(
        (Path(__file__).resolve().parents[1]/'config/sitl_baselines.json').read_text())['baselines'])
    p.add_argument('--px4', type=Path, required=True)
    p.add_argument('--agent-source', type=Path, required=True)
    p.add_argument('--agent', type=Path, required=True)
    p.add_argument('--receipt', type=Path, help='Successful baseline_env setup --build receipt')
    p.add_argument('--diagnostic-existing-build', action='store_true',
                   help='Explicitly allow unattested cached binaries; cannot qualify environment')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seconds', type=float, default=60)
    a = p.parse_args()
    if not math.isfinite(a.seconds) or not 10 <= a.seconds <= 300:
        p.error('--seconds must be finite and in 10..300')
    if bool(a.receipt) == a.diagnostic_existing_build:
        p.error('Select either --receipt or --diagnostic-existing-build')
    a.output.mkdir(parents=True, exist_ok=False)
    report = dict(passive_checks_passed=False, environment_qualified=False,
                  flight_qualified=False, diagnostic_existing_build=a.diagnostic_existing_build,
                  error=None, processes={}, streams={}, clock=[],
                  source_hashes={name: digest(Path(__file__).parent/name) for name in
                      ('baseline_smoke.py', 'baseline_env.py', 'probe_clock.py', 'run_stack.py')},
                  manifest_sha256=digest(MANIFEST))
    children = {}; handles = []; node = None; gz_node = None; rclpy = None
    wall_samples = []; start = start_wall = None
    clock_samples = []; clock_lock = threading.Lock()
    interrupted = False
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    previous = {sig: signal.signal(sig, interrupt) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        loopback_only()
        px4, agent = a.px4.resolve(), a.agent.resolve()
        preflight = inspect(a.baseline, px4, a.agent_source.resolve(), agent)
        (a.output/'preflight.json').write_text(json.dumps(preflight, indent=2)+'\n')
        if not preflight['passed']:
            raise RuntimeError('Dependency preflight failed; inspect preflight.json')
        if a.receipt:
            receipt = json.loads(a.receipt.read_text())
            if (receipt.get('passed') is not True or receipt.get('baseline') != a.baseline or
                receipt.get('manifest_sha256') != digest(MANIFEST) or
                receipt.get('binary_hashes') != dict(px4=digest(px4/'build/px4_sitl_default/bin/px4'),
                                                    agent=digest(agent))):
                raise RuntimeError('Build receipt is incomplete or binary identities differ')
            report['build_receipt_sha256'] = digest(a.receipt)
        import rclpy
        from rclpy.qos import qos_profile_sensor_data
        from ament_index_python.packages import get_package_prefix
        from px4_msgs.msg import VehicleStatus, VehicleLocalPosition
        from gz.transport13 import Node as GzNode
        from gz.msgs10.clock_pb2 import Clock
        prefix = Path(get_package_prefix('px4_msgs'))
        topics = {name: schema_topic(px4, prefix, schema, topic) for name, schema, topic in (
            ('status', 'VehicleStatus.msg', '/fmu/out/vehicle_status'),
            ('position', 'VehicleLocalPosition.msg', '/fmu/out/vehicle_local_position'))}
        rclpy.init(); node = rclpy.create_node('sitl_passive_baseline')
        report['streams'] = {name: [] for name in topics}
        def receive(name, message):
            row = dict(timestamp_us=int(message.timestamp), wall_ns=time.time_ns(),
                       monotonic_ns=time.monotonic_ns(), publishers=node.count_publishers(topics[name]))
            if name == 'status':
                row['disarmed'] = message.arming_state == VehicleStatus.ARMING_STATE_DISARMED
            report['streams'][name].append(row)
        subscriptions = [node.create_subscription(cls, topics[name],
                          lambda msg, name=name: receive(name, msg), qos_profile_sensor_data)
                         for name, cls in (('status', VehicleStatus), ('position', VehicleLocalPosition))]
        def clock(message):
            with clock_lock:
                clock_samples.append(dict(sim_ns=message.sim.sec*1000000000+message.sim.nsec,
                                          receipt_monotonic_ns=time.monotonic_ns()))
        env = simulation_environment(px4, os.environ)
        # Gazebo transport reads its partition when the node is constructed.
        # Require the caller to set the same unique partition before imports.
        report['server_config_sha256'] = digest(env['GZ_SIM_SERVER_CONFIG_PATH'])
        runtime = a.output.resolve()/'runtime'; runtime.mkdir()
        report['environment'] = {k:v for k,v in env.items() if k.startswith(('ROS_', 'RMW_', 'PX4_', 'GZ_'))}
        def spawn(label, argv):
            handle = (a.output/(label+'.log')).open('w'); handles.append(handle)
            children[label] = subprocess.Popen([str(x) for x in argv], cwd=runtime, env=env,
                stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
        spawn('agent', [agent, 'udp4', '-p', '8888'])
        spawn('gazebo', ['gz', 'sim', '-r', '-s', px4/'Tools/simulation/gz/worlds/default.sdf'])
        spawn('sitl', [px4/'build/px4_sitl_default/bin/px4', '-d', px4/'build/px4_sitl_default/etc'])
        start, start_wall = time.monotonic_ns(), time.time_ns()
        ready = None; deadline = time.monotonic()+90+a.seconds
        while True:
            if any(child.poll() is not None for child in children.values()):
                raise RuntimeError('Simulator or Agent terminated unexpectedly; inspect child logs')
            if time.monotonic() > deadline:
                raise RuntimeError('Passive telemetry/clock startup or observation timed out')
            rclpy.spin_once(node, timeout_sec=.05)
            # Observe the clock after DDS confirms the bridge started. Gazebo is
            # explicitly supervised; PX4 never mistakes our subscriber for it.
            if gz_node is None and report['streams']['status']:
                gz_node = GzNode()
                if not gz_node.subscribe(Clock, '/world/default/clock', clock):
                    raise RuntimeError('Gazebo clock subscription failed')
            now = time.monotonic_ns()
            wall_samples.append(dict(monotonic_ns=now, wall_ns=time.time_ns()))
            if any(not row['disarmed'] for row in report['streams']['status']):
                raise RuntimeError('Unexpected armed state; passive run failed without issuing commands')
            command_writers = [topic for topic, _ in node.get_topic_names_and_types()
                               if topic.startswith('/fmu/in/') and node.count_publishers(topic)]
            if command_writers:
                raise RuntimeError('Unexpected PX4 input writer: '+str(command_writers))
            if ready is None and all(report['streams'].values()) and clock_samples:
                ready = now
            if ready is not None and (now-ready)/1e9 >= a.seconds:
                break
        report['host_clock'] = summarize(wall_samples, start, start_wall, a.seconds)
        # The transport callback runs on another thread. Freeze its evidence and
        # sample the end clock under the same lock: a later callback must never
        # appear to precede an already captured end time or alter the verdict.
        with clock_lock:
            report['clock'] = list(clock_samples)
            now = time.monotonic_ns()
        report['clock_end_monotonic_ns'] = now
        report['gazebo_clock_passed'] = validate_gazebo_clock(report['clock'], now)
        report['telemetry_passed'] = all(validate_stream(rows, now) for rows in report['streams'].values())
        report['observation_duration_s'] = (now-ready)/1e9
        report['passive_checks_passed'] = (report['telemetry_passed'] and
            report['gazebo_clock_passed'] and report['host_clock']['passed'])
        # Host clock is only one domain. This does not establish a native-to-Agent
        # mapping bound or the guarded command/flight acceptance contract.
    except KeyboardInterrupt:
        interrupted = True; report['error'] = 'Interrupted; incomplete run'
    except Exception as error:
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        if 'clock_end_monotonic_ns' not in report:
            with clock_lock:
                report['clock'] = list(clock_samples)
        if start is not None:
            report['host_clock'] = summarize(wall_samples, start, start_wall, a.seconds)
        if gz_node is not None:
            gz_node.unsubscribe('/world/default/clock')
        if node is not None:
            node.destroy_node()
        if rclpy is not None and rclpy.ok():
            rclpy.shutdown()
        for label, child in children.items():
            entry = dict(pid=child.pid, returncode_before_shutdown=child.poll(), signals=[])
            report['processes'][label] = entry
            if child.poll() is None:
                signal_child(label, child, signal.SIGINT, entry)
        for label, child in children.items():
            entry = report['processes'][label]
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    child.wait(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    signal_child(label, child, sig, entry)
            child.wait(timeout=5)
            entry['returncode'] = child.returncode
            entry['clean'] = clean_exit(label, entry)
        for handle in handles:
            handle.close()
        report['shutdown_passed'] = bool(children) and all(e['clean'] for e in report['processes'].values())
        report['passive_checks_passed'] = bool(report['passive_checks_passed'] and
                                               report['shutdown_passed'] and not report['error'])
        (a.output/'smoke.json').write_text(json.dumps(report, indent=2)+'\n')
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    print(json.dumps({k:v for k,v in report.items() if k not in ('streams', 'clock', 'host_clock')}, indent=2))
    return 130 if interrupted else int(not report['passive_checks_passed'])


if __name__ == '__main__':
    raise SystemExit(main())
