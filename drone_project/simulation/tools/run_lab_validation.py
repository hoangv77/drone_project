#!/usr/bin/env python3
"""Reproducible isolated modern-PX4 lab run; never relax flight-safety gates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET

PIN = '97a3c7f01793e2b0b9e5a30425b8e88e69741f27'
PACKAGES = ('px4_interface_node', 'safety_monitor', 'state_machine_manager')
TARGETS = {'test_03_command_rejection',
           'test_00_ambiguous_safety_source_refuses_cached_readiness',
           'test_43_translated_clock_lag_cannot_confirm_land',
           'test_13_advancing_old_attitude_starts_recovery',
           'test_14_future_attitude_cannot_renew_stabilization',
           'test_15_advancing_old_native_status_cannot_confirm_launch',
           'test_16_future_native_status_cannot_renew_lease',
           'test_17_repeated_attitude_expires_after_unlock',
           'test_18_inverted_held_attitude_refuses_start',
           'test_19_old_native_sample_with_fresh_query_is_rejected',
           'test_20_unknown_native_age_is_not_verified',
           'test_permanently_lost_arm_reply_faults_without_retry_or_reset',
           'test_unknown_and_unlatched_refuse_without_commands',
           'test_12_arm_reply_precedes_pending_state_handoff',
           'test_40_airborne_land_rejection_and_lost_ack',
           'test_41_delayed_land_requires_ack_and_later_active_mode',
           'test_42_land_transition_timeout_and_late_ack_cannot_confirm_retry',
           'test_10_rejected_airborne_land_faults_without_forced_disarm',
           'test_11_expired_attitude_cannot_stabilize',
           'test_delayed_arm_reply_stops_progress_and_never_retries_arm'}


def current_target_coverage(build):
    """Never let an earlier CTest run's completion markers fill a coverage gap."""
    coverage = {}
    for tag_file in build.glob('*/Testing/TAG'):
        tag = tag_file.read_text().splitlines()[0]
        path = tag_file.parent/tag/'Test.xml'
        if not path.exists(): continue
        for test in ET.parse(path).getroot().iter('Test'):
            if test.get('Status') != 'passed': continue
            for value in test.iter('Value'):
                for line in (value.text or '').splitlines():
                    if 'QA_TARGET ' in line:
                        record = json.loads(line.split('QA_TARGET ', 1)[1])
                        coverage[record['test']] = record
    return coverage


def qualified_workload_clock(clock, monitor_alive, workload_end_ns):
    samples = clock.get('samples', [])
    return bool(monitor_alive and clock.get('passed') is True
                and clock.get('observed_duration_s', 0) >= 60 and samples
                and abs(workload_end_ns-samples[-1]['monotonic_ns']) <= 200000000)


def record_trial_qualification(suite_path, report):
    """Keep partial evidence intact even when a trial writer was interrupted."""
    try:
        suite = json.loads(suite_path.read_text())
    except (OSError, ValueError):
        return
    for trial in suite['trials']:
        trial['workload_clock_qualified'] = report.get('workload_clock_passed') is True
        trial['qualified_passed'] = (trial['passed'] is True and report['environment_validated']
                                     and report['phases'].get('simulation-unit') == 0)
    suite_path.write_text(json.dumps(suite, indent=2)+'\n')


def workload_cpus(allowed, monitor_cpu):
    if monitor_cpu not in allowed or len(allowed) < 2:
        raise ValueError('Clock monitor CPU must be allowed and leave at least one workload CPU')
    return sorted(allowed - {monitor_cpu})


def cpu_accounting():
    root = Path('/sys/fs/cgroup')
    return {name: (root/name).read_text().strip()
            for name in ('cpu.max', 'cpu.stat', 'cpuset.cpus.effective') if (root/name).is_file()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--px4', type=Path, default=Path.home()/'PX4-Autopilot')
    parser.add_argument('--agent', type=Path, default=Path(os.environ.get('MICRO_XRCE_AGENT',
                        str(Path.home()/'Micro-XRCE-DDS-Agent/build/MicroXRCEAgent'))))
    parser.add_argument('--reuse-workspace', type=Path, help='Reuse a hash-verified clean build')
    parser.add_argument('--reuse-evidence', type=Path, help='Original evidence for --reuse-workspace')
    parser.add_argument('--monitor-cpu', type=int, help='Linux CPU reserved for clock probes')
    parser.add_argument('--build-jobs', type=int, default=4, help='Maximum concurrent build jobs')
    args = parser.parse_args()
    if args.build_jobs < 1:
        parser.error('--build-jobs must be positive')
    probe_prefix = []
    cpus = None
    if args.monitor_cpu is not None:
        if not hasattr(os, 'sched_getaffinity') or not shutil.which('taskset'):
            parser.error('--monitor-cpu requires Linux CPU affinity and taskset')
        try:
            cpus = workload_cpus(os.sched_getaffinity(0), args.monitor_cpu)
        except ValueError as error:
            parser.error(str(error))
        probe_prefix = ['taskset', '-c', str(args.monitor_cpu)]
    source = args.source.resolve(); output = args.output.resolve(); px4 = args.px4.resolve()
    if output.exists() and any(output.iterdir()):
        parser.error('--output must be new or empty; preserve previous evidence')
    output.mkdir(parents=True, exist_ok=True)
    if bool(args.reuse_workspace) != bool(args.reuse_evidence):
        parser.error('--reuse-workspace and --reuse-evidence must be supplied together')
    workspace = (args.reuse_workspace.resolve() if args.reuse_workspace else
                 Path(tempfile.mkdtemp(prefix='drone-phase2a-', dir='/var/tmp')))
    report = dict(workspace=str(workspace), source=str(source), px4_commit=PIN, phases={},
                  environment_validated=False, flight_safety_passed=False, phase_intervals={},
                  clock_probe_cpu=args.monitor_cpu, workload_cpus=cpus, build_jobs=args.build_jobs,
                  cpu_accounting_at_start=cpu_accounting())
    env = dict(os.environ, ROS_LOCALHOST_ONLY='1', ROS_DOMAIN_ID='71',
               PX4_ROOT=str(px4), PX4_COMPATIBILITY_PROFILE='modern_px4',
               CMAKE_BUILD_PARALLEL_LEVEL=str(args.build_jobs), PYTHONNOUSERSITE='1')
    env['MICRO_XRCE_AGENT'] = str(args.agent.resolve())
    monitor = None; monitor_log = None

    def save():
        (output/'validation.json').write_text(json.dumps(report, indent=2)+'\n')

    def phase(name, command, cwd=workspace):
        print(f'PHASE {name}', flush=True)
        interval = {'start_monotonic_ns': time.monotonic_ns()}
        with (output/(name+'.log')).open('w') as handle:
            result = subprocess.run(command, cwd=cwd, env=env, stdout=handle, stderr=subprocess.STDOUT)
        interval['end_monotonic_ns'] = time.monotonic_ns()
        interval['cpu_accounting'] = cpu_accounting()
        report['phase_intervals'][name] = interval
        report['phases'][name] = result.returncode; save()
        return result.returncode

    try:
        actual = subprocess.check_output(['git', '-C', str(px4), 'rev-parse', 'HEAD'], text=True).strip()
        if actual != PIN:
            raise RuntimeError('Installed PX4 source differs from pinned modern firmware')
        if not args.agent.is_file(): raise RuntimeError('DDS Agent binary is unavailable')
        report['agent_binary'] = str(args.agent.resolve())
        report['agent_sha256'] = hashlib.sha256(args.agent.read_bytes()).hexdigest()
        if 'microsoft' in Path('/proc/sys/kernel/osrelease').read_text().lower():
            ntp = subprocess.run(['systemctl', 'is-active', '--quiet', 'systemd-timesyncd']).returncode == 0
            implicit = Path('/sys/module/hv_utils/parameters/timesync_implicit').read_text().strip()
            if ntp or implicit != 'Y':
                raise RuntimeError('Use wsl_clock_session.sh; competing WSL clock authority is not qualified')
        probe = source/'drone_project/simulation/tools/probe_clock.py'
        if phase('clock-preflight', [*probe_prefix, sys.executable, str(probe), '--seconds', '60',
                                   '--output', str(output/'clock-preflight.json')]):
            raise RuntimeError('Clock preflight failed; no build or flight tests started')
        monitor_log = (output/'clock-workload.log').open('w')
        ready = output/'clock-workload.ready'
        monitor = subprocess.Popen([*probe_prefix, sys.executable, str(probe), '--seconds', '3600',
                                    '--output', str(output/'clock-workload.json'), '--ready-file', str(ready)],
                                   stdout=monitor_log, stderr=subprocess.STDOUT, start_new_session=True)
        deadline = time.monotonic() + 5
        while not ready.exists():
            if monitor.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError('Continuous clock probe failed to start before the workload')
            time.sleep(.01)
        if cpus is not None:
            os.sched_setaffinity(0, cpus)
        snapshot = workspace/'source'
        # Stage Git-visible inputs only, never inherited build/install/runtime trees.
        # copy() gives them fresh Linux mtimes instead of host/DrvFS timestamps.
        if args.reuse_workspace:
            original = json.loads((args.reuse_evidence/'validation.json').read_text())
            if original['workspace'] != str(workspace) or original['phases'].get('schema-verify') != 0:
                raise RuntimeError('Build reuse lacks original verified-schema evidence')
            hashes = json.loads((args.reuse_evidence/'source-hashes.json').read_text())
            for relative, expected in hashes.items():
                if hashlib.sha256((snapshot/relative).read_bytes()).hexdigest() != expected:
                    raise RuntimeError('Staged source changed since build: '+relative)
                if relative != 'drone_project/simulation/tools/run_lab_validation.py' and (
                    hashlib.sha256((source/relative).read_bytes()).hexdigest() != expected):
                    raise RuntimeError('Current application/source differs from reused build: '+relative)
            report['verified_build_reused_from'] = str(args.reuse_evidence.resolve())
        else:
            snapshot.mkdir()
            tracked = subprocess.check_output(['git', '-C', str(source), 'ls-files', '-z',
                                              '--', 'drone_project', 'deployment'])
            untracked = subprocess.check_output(['git', '-C', str(source), 'ls-files', '-z',
                '--others', '--exclude-standard', '--', 'drone_project', 'deployment'])
            for relative in sorted(set((tracked+untracked).decode().strip('\0').split('\0'))):
                if not relative: continue
                path = source/relative
                if path.is_symlink() or not path.is_file():
                    raise RuntimeError('Source input must be an existing regular file: '+relative)
                target = snapshot/relative; target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(path, target)
            hashes = {p.relative_to(snapshot).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in snapshot.rglob('*') if p.is_file()}
        (output/'source-hashes.json').write_text(json.dumps(hashes, indent=2, sort_keys=True)+'\n')
        requirements = source/'drone_project/simulation/requirements-lab.txt'
        report['runtime_requirements_sha256'] = hashlib.sha256(requirements.read_bytes()).hexdigest()
        report['orchestrator_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        venv = workspace/'lab-venv'
        if phase('python-venv', [sys.executable, '-m', 'venv', '--without-pip', '--system-site-packages', str(venv)]):
            raise RuntimeError('Isolated runtime creation failed')
        site = venv/'lib'/f'python{sys.version_info.major}.{sys.version_info.minor}'/'site-packages'
        if phase('python-dependencies', [sys.executable, '-m', 'pip', 'install', '--upgrade',
                '--only-binary=:all:', '--no-deps', '--target', str(site), '-r', str(requirements)]):
            raise RuntimeError('Pinned SITL runtime dependencies unavailable')
        env['PATH'] = str(venv/'bin')+os.pathsep+env['PATH']; env['VIRTUAL_ENV'] = str(venv)
        if phase('python-runtime', ['bash', '-c', 'source /opt/ros/humble/setup.bash; exec '+shlex.join([str(venv/'bin/python3'), '-c',
                'import pymavlink, fastcrc, lxml, rclpy, gz.transport13; '
                'from importlib.metadata import version; '
                'print({n:version(n) for n in ("pymavlink","fastcrc","lxml")})'])]):
            raise RuntimeError('SITL runtime import preflight failed')
        schema = snapshot/'deployment/cm5/schema.py'
        if not args.reuse_workspace and phase('schema-prepare', [sys.executable, str(schema), 'prepare', str(workspace), str(px4),
                                    PIN, '--profile', 'modern_px4']):
            raise RuntimeError('Pinned schema preparation failed')
        paths = [str(workspace/'px4_msgs')]+[str(snapshot/'drone_project'/p) for p in PACKAGES]
        ros = 'source /opt/ros/humble/setup.bash; '
        if not args.reuse_workspace and phase('build', ['bash', '-c', ros+'exec '+shlex.join([
                'colcon', 'build', '--merge-install', '--executor', 'sequential', '--base-paths', *paths,
                '--cmake-args', '-DPX4_COMPATIBILITY_PROFILE=modern_px4'])]):
            raise RuntimeError('Current modern packages failed to build')
        ros += 'source '+shlex.quote(str(workspace/'install/local_setup.bash'))+'; '
        if phase('schema-verify', [sys.executable, str(schema), 'verify', str(workspace),
                                  str(workspace/'install'), '--profile', 'modern_px4',
                                  '--firmware-commit', PIN]):
            raise RuntimeError('Installed firmware/message contract failed verification')
        shutil.copy(workspace/'schema.json', output/'schema.json')
        phase('ros-tests', ['bash', '-c', ros+'exec '+shlex.join([
            'colcon', 'test', '--merge-install', '--executor', 'sequential', '--return-code-on-test-failure',
            '--base-paths', *paths,
            '--packages-select', *PACKAGES, '--ctest-args', '-j1'])])
        phase('ros-results', ['bash', '-c', ros+'exec colcon test-result --verbose'])
        with tarfile.open(output/'ros-raw.tar.gz', 'w:gz') as archive:
            for path in (workspace/'build').rglob('*'):
                if path.is_file() and (path.suffix == '.log' or
                    (path.suffix == '.xml' and ('test_results' in path.parts or 'Testing' in path.parts))):
                    archive.add(path, arcname=path.relative_to(workspace).as_posix())
        coverage = current_target_coverage(workspace/'build')
        (output/'target-coverage.json').write_text(json.dumps(list(coverage.values()), indent=2)+'\n')
        report['target_assertions_executed'] = TARGETS <= set(coverage)
        tools = snapshot/'drone_project/simulation/tools'
        # QA-only helper regressions can be newer than a verified application build.
        qa = source/'drone_project/simulation/test'
        report['qa_source_hashes'] = {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in qa.glob('test_*.py')}
        phase('simulation-unit', [str(venv/'bin/python3'), '-m', 'unittest', 'discover', '-s', str(qa), '-v'])
        env.update(ROS_DOMAIN_ID='72', GZ_PARTITION='phase2a-'+workspace.name)
        phase('sitl-suite', ['bash', '-c', ros+'exec '+shlex.join([
            sys.executable, str(tools/'run_suite.py'), '--cases', 'valid', 'unfavorable_orientation',
            'below_threshold', 'launch_timeout', 'operator_abort', '--output', str(output/'sitl.json')])])
        report['flight_safety_passed'] = report['phases']['sitl-suite'] == 0
        sitl = json.loads((output/'sitl.json').read_text())
        report['sitl_terminal_sources_fresh'] = (len(sitl['trials']) == 5 and all(
            t.get('terminal_telemetry_fresh') is True and t.get('terminal_mission_fresh') is True
            and t.get('terminal_native_verified') is True
            for t in sitl['trials']))
    except Exception as error:
        report['error'] = str(error)
    finally:
        if monitor is not None:
            workload_end = time.monotonic_ns()
            monitor_alive = monitor.poll() is None
            if monitor_alive: monitor.send_signal(signal.SIGINT)
            monitor.wait(timeout=10)
            monitor_log.close()
            clock_path = output/'clock-workload.json'
            if clock_path.exists():
                clock = json.loads(clock_path.read_text())
                report['clock_monitor_covered_workload'] = monitor_alive
                report['workload_clock_passed'] = qualified_workload_clock(clock, monitor_alive, workload_end)
        report['ros_environment_validated'] = (report.get('workload_clock_passed') is True
            and report['phases'].get('ros-tests') == 0
            and report['phases'].get('ros-results') == 0
            and report.get('target_assertions_executed') is True)
        report['environment_validated'] = (report['ros_environment_validated']
            and report.get('sitl_terminal_sources_fresh') is True)
        report['qualified_flight_safety_passed'] = bool(report['environment_validated']
            and report['flight_safety_passed'] and report['phases'].get('simulation-unit') == 0)
        record_trial_qualification(output/'sitl.json', report)
        save()
    print(json.dumps(report, indent=2), flush=True)
    return int(not report['qualified_flight_safety_passed'])


if __name__ == '__main__': raise SystemExit(main())
