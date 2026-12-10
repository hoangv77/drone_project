#!/usr/bin/env python3
"""Explicit operator request + physical release + timestamped ROS metrics."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import time
import rclpy
from gz.transport13 import Node as GzNode
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.double_pb2 import Double
from gz.msgs10.double_v_pb2 import Double_V
from gz.msgs10.contacts_pb2 import Contacts
from px4_interface_node.msg import DroneState
from px4_interface_node.srv import ExecuteCommand
from px4_msgs.msg import TimesyncStatus, VehicleAttitude, VehicleCommandAck, VehicleStatus
from safety_monitor.msg import SafetyStatus
from state_machine_manager.msg import MissionState as M, NativeLaunchStatus
from std_srvs.srv import Trigger
from verdict import evaluate
from evidence import StartupReadiness, SourceProgress, command_log_evidence, final_outcome, ground_evidence
from release_envelope import assess_plan
from readiness import ground_checks
from diagnostics import motion_record, motion_coverage, contact_record


class UnsupportedPlan(RuntimeError):
    pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenario', default='valid')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--command-log', type=Path, help='Current trial coordinator log from run_stack')
    parser.add_argument('--diagnostic-drop', action='store_true')
    args = parser.parse_args()
    cases = json.loads((Path(__file__).resolve().parents[1]/'config/scenarios.json').read_text())
    case = cases[args.scenario]
    admission = assess_plan(case)
    if args.scenario in ['command_rejection','communication_loss','safety_denial']:
        raise SystemExit('Use isolated ROS contract tests for controlled fault injection; see README')
    rclpy.init(); node = rclpy.create_node('explicit_sitl_throw_test')
    data = {}; records = []; started = time.monotonic(); release_at = None
    drone_sequence = 0
    native_detection = None; stabilized_at = None; release_sim_t = None; ground_stable_at = None
    truth_records = []
    drone_progress = SourceProgress(); mission_progress = SourceProgress(); safety_progress = SourceProgress()
    native_progress = SourceProgress(limit=1.2)
    startup_qualified_at = None
    acknowledgments = []; statuses = []; mission_records = []; timesync_records = []
    readiness = StartupReadiness()
    drone_records = []; safety_records = []; native_records = []
    topics = {'drone': '/drone/state', 'safety': '/drone/safety_status',
              'mission': '/drone/mission_state', 'native': '/simulation/native_launch_status'}
    progress = dict(drone=drone_progress, safety=safety_progress, mission=mission_progress, native=native_progress)

    def writer(key):
        endpoints = node.get_publishers_info_by_topic(topics[key])
        return bytes(endpoints[0].endpoint_gid).hex() if len(endpoints) == 1 else None

    def fresh(key, now, current):
        return current is not None and current == progress[key].writer and progress[key].fresh(now)

    trajectory_verified = False
    diagnostic_records = []; contact_records = []; launch_refused = False
    gz_node = GzNode()
    def truth(message):
        for pose in message.pose:
            if pose.name == 'drone_phase6_0':
                q=pose.orientation
                if not all(math.isfinite(value) for value in
                           (q.w, q.x, q.y, q.z, pose.position.x, pose.position.y, pose.position.z)):
                    continue
                truth_records.append({'t':time.monotonic()-started,
                    'sim_t':message.header.stamp.sec+message.header.stamp.nsec*1e-9,
                    'x':pose.position.x,'y':pose.position.y,'z':pose.position.z,
                    'tilt_rad':math.acos(max(-1,min(1,1-2*(q.x*q.x+q.y*q.y))))})
    gz_node.subscribe(Pose_V,'/world/throw_world/pose/info',truth)
    def released(message):
        nonlocal release_at, release_sim_t
        release_at=time.monotonic(); release_sim_t=message.data
    gz_node.subscribe(Double,'/phase6/released',released)
    def motion(message):
        row = motion_record(list(message.data),time.monotonic()-started)
        if row is not None: diagnostic_records.append(row)
    def contact(message):
        contact_records.append(contact_record(message,time.monotonic()-started))
    gz_node.subscribe(Double_V,'/phase2c/diagnostics',motion)
    gz_node.subscribe(Contacts,'/phase2c/contacts',contact)
    def truth_stable():
        samples=list(truth_records)
        if len(samples)<3 or samples[-1]['t'] < time.monotonic()-started-0.3: return False
        recent=[s for s in samples if s['sim_t'] >= samples[-1]['sim_t']-1.1]
        if recent[-1]['sim_t']-recent[0]['sim_t']<1.0: return False
        for before,after in zip(recent,recent[1:]):
            dt=after['sim_t']-before['sim_t']
            if not 0 < dt <= 0.5: return False
            speed=math.sqrt(sum((after[k]-before[k])**2 for k in ['x','y','z']))/dt
            if speed>=0.7 or after['tilt_rad']>=0.17 or after['z']<=0.1: return False
        return True
    def record(key, message):
        nonlocal native_detection, stabilized_at, drone_sequence
        if key in ('drone', 'mission', 'safety'):
            stamp = message.last_update_time if key == 'drone' else message.timestamp
            source = writer(key)
            if (source is None or stamp.sec <= 0 or stamp.nanosec >= 1000000000
                    or not progress[key].observe(stamp.sec * 1000000000 + stamp.nanosec,
                                                 time.time_ns(), time.monotonic(), source)):
                return
        t = time.monotonic()
        if key == 'native':
            query = message.source_stamp
            prior = data.get('native')
            source = writer(key)
            if (source is None or query.sec <= 0 or query.nanosec >= 1000000000
                    or not message.sample_age_valid or message.sample_age_us >= 1200000
                    or message.px4_timestamp <= (prior.px4_timestamp if prior else 0)
                    or not native_progress.observe(query.sec * 10**9 + query.nanosec, time.time_ns(), t, source)):
                return
        data[key] = message
        if key == 'drone':
            drone_sequence += 1
            drone_records.append(dict(t=t-started, **{k:getattr(message,k) for k in
                ('armed','landed','command_pending','ready_to_arm','pre_flight_checks_pass',
                 'status_fresh','local_position_fresh','land_detected_fresh','flight_mode')}))
            records.append({'t':t-started,'z_ned':message.z if math.isfinite(message.z) else None,
                            'landed':message.landed,'armed':message.armed})
        if key == 'safety':
            safety_records.append(dict(t=t-started, **{k:getattr(message,k) for k in
                ('level','phase','telemetry_healthy','launch_permitted','autonomous_flight_permitted',
                 'reason','launch_block_reason','autonomous_flight_block_reason')}))
        if key == 'native':
            native_records.append(dict(t=t-started, query_wall_ns=message.source_stamp.sec * 10**9
                + message.source_stamp.nanosec, sample_age_us=message.sample_age_us,
                sample_age_valid=message.sample_age_valid, **{k:getattr(message,k) for k in
                ('px4_timestamp','armed','lockdown','kill','termination')}))
        if key == 'native' and release_at is not None and message.armed and not message.lockdown and native_detection is None:
            native_detection = t
        if key == 'mission':
            mission_records.append(dict(t=t-started, state=message.state_name,
                                        sequence=message.transition_sequence, reason=message.transition_reason))
            if (message.current_state == M.STANDBY and message.mission_result == M.RESULT_SUCCEEDED
                    and stabilized_at is None):
                stabilized_at = t
        if key == 'attitude':
            q = message.q; tilt = math.acos(max(-1,min(1,1-2*(q[1]**2+q[2]**2))))
            records.append({'t':t-started, 'tilt_rad':tilt})
    subscriptions = []
    for key, kind, topic in [('drone',DroneState,'/drone/state'), ('safety',SafetyStatus,'/drone/safety_status'),
                              ('mission',M,'/drone/mission_state'),('native',NativeLaunchStatus,'/simulation/native_launch_status'),
                              ('attitude',VehicleAttitude,'/fmu/out/vehicle_attitude')]:
        qos = rclpy.qos.qos_profile_sensor_data if key == 'attitude' else 10
        subscriptions.append(node.create_subscription(kind, topic, lambda m,k=key: record(k,m), qos))
    def wire_ack(m):
        acknowledgments.append(dict(observation=len(acknowledgments) + 1,
            receipt_wall_ns=time.time_ns(), receipt_monotonic_ns=time.monotonic_ns(),
            **{k:getattr(m,k) for k in ('timestamp','command','target_system',
               'target_component','from_external','result','result_param1','result_param2')}))
    def wire_timesync(m):
        timesync_records.append(dict(receipt_wall_ns=time.time_ns(), receipt_monotonic_ns=time.monotonic_ns(),
            **{k:getattr(m,k) for k in ('timestamp','source_protocol','remote_timestamp',
               'observed_offset','estimated_offset','round_trip_time')}))
    def wire_status(m):
        statuses.append(dict(timestamp=m.timestamp, system_id=m.system_id, component_id=m.component_id,
                             armed=m.arming_state == VehicleStatus.ARMING_STATE_ARMED,
                             nav_state=m.nav_state, pre_flight_checks_pass=m.pre_flight_checks_pass))
    # Do not add a subscriber to vehicle_command: the adapter requires exactly
    # one command consumer. Read its guarded service results from the trial log.
    for kind, topic, callback in [(VehicleCommandAck,'/fmu/out/vehicle_command_ack_v1',wire_ack),
                                  (VehicleStatus,'/fmu/out/vehicle_status_v4',wire_status),
                                  (TimesyncStatus,'/fmu/out/timesync_status',wire_timesync)]:
        subscriptions.append(node.create_subscription(kind, topic, callback, rclpy.qos.qos_profile_sensor_data))
    def until(predicate, timeout):
        deadline=time.monotonic()+timeout
        while not predicate():
            if time.monotonic() >= deadline:
                raise TimeoutError('SITL readiness/outcome deadline: '+str({k:str(v) for k,v in data.items() if k in ['safety','mission']}))
            rclpy.spin_once(node, timeout_sec=0.02)
    def call(client, request, ready=None):
        if not client.wait_for_service(timeout_sec=10): raise TimeoutError('Service unavailable')
        if ready is not None and not ready():
            raise RuntimeError('Readiness lost before service dispatch')
        future=client.call_async(request); until(future.done,10); return future.result()
    def release_model():
        release=subprocess.run(['gz','service','-s','/phase6/release','--reqtype','gz.msgs.Boolean',
            '--reptype','gz.msgs.Boolean','--timeout','2000','--req','data: true'],capture_output=True,text=True,timeout=4)
        if release.returncode or 'data: true' not in release.stdout: raise RuntimeError('Simulator release failed: '+release.stdout+release.stderr)
        until(lambda:release_at is not None,6)
    outcome = 'error'; detail = ''
    execution_ok = False
    try:
        command=node.create_client(ExecuteCommand,'/drone/execute_command')
        def initial_ready():
            now = time.monotonic()
            return (fresh('drone', now, writer('drone')) and data['drone'].status_fresh
                    and fresh('safety', now, writer('safety')) and fresh('mission', now, writer('mission'))
                    and all(ok for _, ok in ground_checks(data['drone'], data['safety'])))
        until(initial_ready, 90)
        if data['drone'].flight_mode != 'LOITER':
            request=ExecuteCommand.Request(); request.command=request.SET_MODE; request.mode='LOITER'
            result=call(command,request,initial_ready)
            if not result.success: raise RuntimeError(result.message)
        after_mode = drone_sequence
        # First-ready can precede native GNSS/barometer calibration. Qualify
        # continuous readiness through that transient before requesting start.
        # The coordinator still performs its own guarded preflight transaction.
        def startup_ready():
            now = time.monotonic()
            drone, safety, native = (data.get(key) for key in ('drone', 'safety', 'native'))
            pose = truth_records[-1] if truth_records else None
            writers = {key: writer(key) for key in topics}
            return readiness.observe(now, (
                ('gazebo_pose_missing_or_stale', pose and 0 <= now-started-pose['t'] < 0.3),
                ('waiting_for_post_mode_samples', drone_sequence >= after_mode+2),
                ('vehicle_status_missing_or_stale', fresh('drone', now, writers['drone']) and drone.status_fresh),
                ('safety_status_missing_or_stale', fresh('safety', now, writers['safety'])),
                ('mission_state_missing_or_stale', fresh('mission', now, writers['mission'])),
                *ground_checks(drone, safety),
                ('vehicle_not_ready_to_arm', drone and drone.ready_to_arm),
                ('loiter_not_observed', drone and drone.flight_mode == 'LOITER'),
                ('safety_launch_denied', safety and safety.launch_permitted),
                ('native_observation_missing_or_stale', fresh('native', now, writers['native'])),
                ('native_lockdown_unconfirmed', native and native.lockdown and not native.armed
                 and not native.kill and not native.termination),
            ), sources=dict(
                drone_stamp_ns=drone_progress.watermark, drone_lease_start_s=drone_progress.received,
                safety_stamp_ns=safety_progress.watermark, safety_lease_start_s=safety_progress.received,
                mission_stamp_ns=mission_progress.watermark, mission_lease_start_s=mission_progress.received,
                native_query_ns=native_progress.watermark, native_lease_start_s=native_progress.received,
                native_sample_us=native.px4_timestamp if native else None,
                native_sample_age_us=native.sample_age_us if native else None,
                pose_sim_s=pose['sim_t'] if pose else None, pose_receipt_s=pose['t'] if pose else None),
                writers=writers)
        until(startup_ready,90)
        startup_qualified_at = time.monotonic()-started
        if args.diagnostic_drop and admission['supported']:
            raise RuntimeError('Diagnostic drop is only for unsupported inputs, without mission start')
        if not admission['supported']:
            launch_refused = True
            if args.diagnostic_drop:
                if data['drone'].armed or data['drone'].command_pending or data['native'].armed or not data['native'].lockdown:
                    raise RuntimeError('Diagnostic drop requires disarmed native lockdown and no pending command')
                release_model()
                until(lambda: diagnostic_records and diagnostic_records[-1]['sim_t'] >= release_sim_t+3.,15)
            raise UnsupportedPlan('Unsupported planned release: '+'; '.join(admission['reasons']))
        start=node.create_client(Trigger,'/drone/mission/start')
        result=call(start,Trigger.Request(),startup_ready)
        if not result.success: raise RuntimeError(result.message)
        until(lambda: data.get('mission') and data['mission'].current_state in
              (M.ARMED_WAITING, M.ABORTED, M.FAULT), 15)
        if data['mission'].current_state != M.ARMED_WAITING:
            outcome = data['mission'].state_name.lower()
            raise RuntimeError('Mission terminated before release: ' + data['mission'].transition_reason)
        if args.scenario == 'operator_abort':
            call(node.create_client(Trigger,'/drone/mission/abort'),Trigger.Request())
        elif case.get('release',True):
            release_model()
        until(lambda: data['mission'].current_state in [M.ABORTED,M.FAULT] or stabilized_at is not None,70)
        state=data['mission']
        outcome=('stabilized' if state.current_state == M.STANDBY and
                 state.mission_result == M.RESULT_SUCCEEDED else state.state_name.lower())
        detail=state.transition_reason
        if outcome=='stabilized':
            until(truth_stable,8)
            ground_stable_at=time.monotonic()
            post=[s for s in list(truth_records) if s['t']>=release_at-started]
            pre=[s for s in list(truth_records) if s['t']<=release_at-started]
            if args.scenario=='valid' and (not pre or max(s['z'] for s in post)<pre[-1]['z']+0.5):
                raise RuntimeError('Ground truth did not show the expected upward throw trajectory')
            if args.scenario=='valid' and min(s['z'] for s in post)<0.05:
                raise RuntimeError('Ground contact before stabilization invalidates a successful throw')
            trajectory_verified = bool(pre and post and max(s['z'] for s in post) >= pre[-1]['z']+0.5)
        execution_ok = True
    except UnsupportedPlan as error:
        outcome = 'unsupported'; detail = str(error); execution_ok = True
    except Exception as error:
        detail=str(error)
    finally:
        terminal_sequence = drone_sequence
        terminal_native_stamp = native_progress.watermark
        terminal_mission_stamp = mission_progress.watermark

        def terminal_verified():
            now = time.monotonic()
            return (drone_sequence > terminal_sequence and fresh('drone', now, writer('drone'))
                    and data['drone'].status_fresh and data['drone'].land_detected_fresh
                    and mission_progress.watermark > terminal_mission_stamp
                    and fresh('mission', now, writer('mission'))
                    and native_progress.watermark > terminal_native_stamp
                    and fresh('native', now, writer('native')) and data['native'].armed == data['drone'].armed
                    and not data['native'].kill and not data['native'].termination)

        terminal_confirmation = False
        try:
            until(terminal_verified, 3)
            terminal_confirmation = terminal_verified()
        except TimeoutError:
            pass
        if not terminal_confirmation:
            execution_ok = False
            detail = (detail + '. ' if detail else '') + 'Independent terminal confirmation timed out'
        # A fresh FAULT observed at shutdown invalidates a previous success.
        if 'mission' in data:
            outcome = final_outcome(data['mission'].state_name,
                                    data['mission'].mission_result == M.RESULT_SUCCEEDED, outcome)
        release_t=None if release_at is None else release_at-started
        heights=[-r['z_ned'] for r in records if r.get('z_ned') is not None and release_t is not None and r['t']>=release_t]
        release_samples=[-r['z_ned'] for r in records if r.get('z_ned') is not None and release_t is not None and r['t']<=release_t]
        initial=release_samples[-1] if release_samples else None
        truth_after=[s for s in list(truth_records) if release_sim_t is not None and s['sim_t']>=release_sim_t]
        ground = ground_evidence(list(truth_records), release_sim_t, time.monotonic()-started)
        truth_before=[s for s in list(truth_records) if release_t is not None and s['t']<=release_t]
        true_initial=None if not truth_before else truth_before[-1]['z']
        try:
            command_log = args.command_log.read_text(errors='replace') if args.command_log else ''
        except OSError:
            command_log = ''
        report={'scenario':args.scenario,'outcome':outcome,'detail':detail,
            'envelope_admission':admission,'launch_refused':launch_refused,
            'diagnostic_drop':args.diagnostic_drop,
            'diagnostics_required':True,
            'diagnostics_coverage':motion_coverage(list(diagnostic_records),release_sim_t,time.monotonic()-started),
            'contact_sensor_observed':bool(contact_records),
            'actual_contact_after_release':bool(release_sim_t is not None and any(
                r['contacts'] and r['sim_t'] >= release_sim_t for r in contact_records)),
            'diagnostic_records':list(diagnostic_records),'contact_records':list(contact_records),
            'startup_readiness_dwell_s':10.0,
            'startup_qualified_at_s':startup_qualified_at,
            'startup_readiness_events':[dict(event, t=event['monotonic_s']-started)
                                        for event in readiness.events],
            'execution_ok':execution_ok,
            'terminal_telemetry_fresh':bool(fresh('drone', time.monotonic(), writer('drone'))
                and data['drone'].status_fresh and data['drone'].land_detected_fresh),
            'terminal_mission_fresh':fresh('mission', time.monotonic(), writer('mission')),
            'terminal_native_required':True,
            'terminal_native_verified':terminal_confirmation,
            'terminal_fence':dict(drone_sequence=terminal_sequence, native_query_ns=terminal_native_stamp,
                                  mission_stamp_ns=terminal_mission_stamp),
            'terminal_command_pending':None if 'drone' not in data else data['drone'].command_pending,
            'terminal_failsafe':None if 'drone' not in data else data['drone'].failsafe or data['drone'].critical_failure,
            'final_armed':None if 'drone' not in data else data['drone'].armed,
            'final_landed':None if 'drone' not in data else data['drone'].landed,
            'final_mode':None if 'drone' not in data else data['drone'].flight_mode,
            'trajectory_verified':trajectory_verified,
            **ground,
            'command_evidence':command_log_evidence(command_log),
            'ground_truth_stable':truth_stable(),
            'ground_truth_peak_altitude_m':max([s['z'] for s in truth_after],default=None),
            'release_sim_time_s':release_sim_t,
            'native_detected':native_detection is not None,
            'release_to_detection_s':None if native_detection is None else native_detection-release_at,
            'release_to_stable_s':None if stabilized_at is None or release_at is None else stabilized_at-release_at,
            'release_to_ground_truth_stable_s':None if ground_stable_at is None or release_at is None else ground_stable_at-release_at,
            'maximum_altitude_loss_m':None if not truth_after or true_initial is None else max(0,true_initial-min(s['z'] for s in truth_after)),
            'estimator_altitude_loss_m':None if not heights or initial is None else max(0,initial-min(heights)),
            'maximum_tilt_rad':max([s['tilt_rad'] for s in truth_after],default=None),
            'records':records,'ground_truth_records':list(truth_records),
            'wire_acknowledgments':acknowledgments,'wire_timesync':timesync_records,
            'wire_statuses':statuses,'mission_records':mission_records,
            'drone_records':drone_records,'safety_records':safety_records,'native_records':native_records,
            'wing_readiness_assumption':'Manually deployed and latched before launch; no software actuator or readiness sensor',
            'limitations':'Detection timing uses ROS receipt time; altitude/tilt use independent Gazebo pose; model propulsion/mass provisional'}
        report['verdict'] = evaluate(report)
        report['policy_refusal_verified'] = bool(launch_refused and execution_ok and not args.diagnostic_drop
            and report['final_armed'] is False and report['terminal_command_pending'] is False
            and report['terminal_telemetry_fresh'] and report['terminal_mission_fresh']
            and report['terminal_native_verified'] and report['final_landed'] is True
            and report['release_sim_time_s'] is None and not report['command_evidence']['commands'])
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({k:v for k,v in report.items() if k not in
            ['records','ground_truth_records','drone_records','safety_records','native_records','diagnostic_records','contact_records','wire_timesync','wire_acknowledgments']},indent=2))
        gz_node.unsubscribe('/world/throw_world/pose/info')
        gz_node.unsubscribe('/phase6/released')
        gz_node.unsubscribe('/phase2c/diagnostics')
        gz_node.unsubscribe('/phase2c/contacts')
        node.destroy_node();rclpy.shutdown()
    raise SystemExit(0 if report['verdict']['passed'] else 1)


if __name__=='__main__': main()
