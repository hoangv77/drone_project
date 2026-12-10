#!/usr/bin/env python3
"""Start the full foreground SITL stack; Ctrl-C stops only its child groups."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time


def signal_child(label, child, sig, entry):
    try:
        if label == 'ros':
            child.send_signal(sig)  # ROS launch owns its own child signaling.
        else:
            os.killpg(child.pid, sig)
    except ProcessLookupError:
        return
    entry['signals'].append(sig.name)


def clean_exit(label, entry):
    status, signals = entry['returncode'], entry['signals']
    if label == 'scenario':
        # 0 is a pass and 1 is an ordinary scenario verdict failure.
        return not signals and status in (0, 1)
    if signals != ['SIGINT'] or entry['returncode_before_shutdown'] is not None:
        return False
    return status == 0 if label == 'ros' else status in (0, -signal.SIGINT, 130)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenario', default='valid')
    parser.add_argument('--test', action='store_true', help='Explicit permission to request launch and run selected test')
    parser.add_argument('--diagnostic-drop', action='store_true', help='Unsupported-input disarmed drop only; never flight acceptance')
    parser.add_argument('--metrics', type=Path, help='Report path for --test')
    parser.add_argument('--evidence-dir', type=Path, help='Retained logs and simulator runtime for this trial')
    args = parser.parse_args()
    if args.diagnostic_drop and not args.test: parser.error('--diagnostic-drop requires --test')
    repo = Path(__file__).resolve().parents[3]
    case = json.loads((repo/'drone_project/simulation/config/scenarios.json').read_text())[args.scenario]
    tools = Path(__file__).resolve().parent
    px4 = Path(os.environ.get('PX4_ROOT', str(Path.home()/'PX4-Autopilot'))).resolve()
    run = (args.evidence_dir or repo/'.phase6/sim').resolve()
    run.mkdir(parents=True, exist_ok=True)
    # Runtime state must be fresh per scenario; never reuse persisted settings.
    trial=args.scenario+'-'+time.strftime('%Y%m%d-%H%M%S')
    runtime = run/('runtime-'+trial)
    env = dict(os.environ, PHASE6_RUN_DIR=str(runtime.parent/runtime.name))
    domain = env.get('ROS_DOMAIN_ID', '61')
    if not domain.isdecimal() or not 1 <= int(domain) <= 99:
        raise SystemExit('SITL requires a dedicated ROS_DOMAIN_ID in 1..99')
    env.update(ROS_LOCALHOST_ONLY='1', ROS_DOMAIN_ID=domain,
               PX4_PARAM_UXRCE_DDS_DOM_ID=domain, PX4_PARAM_UXRCE_DDS_PTCFG='1')
    agent = os.environ.get('MICRO_XRCE_AGENT', str(Path.home()/'Micro-XRCE-DDS-Agent/build/MicroXRCEAgent'))
    if subprocess.run(['pgrep','-x','px4'], capture_output=True).returncode == 0:
        raise SystemExit('A PX4 process is already running; stop it before starting an isolated scenario')
    children = {}; handles = []
    def spawn(label, command, child_env=None):
        handle = (run/(trial+'-'+label+'.log')).open('w'); handles.append(handle)
        process = subprocess.Popen(command, stdout=handle, stderr=subprocess.STDOUT,
                                   env=child_env or env, start_new_session=True)
        children[label] = process
        return process
    try:
        spawn('agent', [agent,'udp4','-p','8888'])
        spawn('sitl', ['bash',str(tools/'run_sitl.sh'),args.scenario])
        spawn('operator', ['python3',str(tools/'operator_link.py')])
        spawn('ros', ['ros2','launch','state_machine_manager','throw_sitl.launch.py',
                      'px4_bin:='+str(px4/'build/px4_sitl_default/bin'),
                      'observer_script:='+str(tools/'native_observer.py'),
                      'manual_wing_state:='+case.get('manual_wing_state','unknown')])
        if args.test:
            metrics = args.metrics or run/(trial+'-metrics.json')
            # Do not use Popen's context manager: __exit__ would wait for a
            # hung test before our finally block can terminate its group.
            test = spawn('scenario', ['python3', str(tools/'run_scenario.py'), '--scenario', args.scenario,
                                     '--output', str(metrics), '--command-log', str(run/(trial+'-ros.log')),
                                     *(['--diagnostic-drop'] if args.diagnostic_drop else [])],
                         dict(env, PYTHONFAULTHANDLER='1'))
            deadline = time.monotonic() + 210
            while test.poll() is None:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Scenario exceeded 210-second wall deadline; inspect '+str(run))
                if any(child.poll() is not None for label, child in children.items() if label != 'scenario'):
                    raise RuntimeError('SITL dependency exited during test; inspect '+str(run))
                time.sleep(0.1)
            result = test.returncode
        else:
            print('SITL stack started. Launch requires /drone/mission/start or a separate run_scenario.py request.', flush=True)
            while True:
                for child in children.values():
                    if child.poll() is not None: raise RuntimeError('Stack process exited; inspect '+str(run))
                time.sleep(0.5)
    except KeyboardInterrupt:
        result = 130 if args.test else 0
    finally:
        exit_observations = {}
        for label, child in reversed(children.items()):
            status = child.poll()
            exit_observations[label] = {'pid': child.pid, 'returncode_before_shutdown': status, 'signals': []}
            if status is None:
                signal_child(label, child, signal.SIGINT, exit_observations[label])
        for label, child in children.items():
            entry = exit_observations[label]
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                signal_child(label, child, signal.SIGTERM, entry)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    signal_child(label, child, signal.SIGKILL, entry)
                    child.wait()
            entry['returncode'] = child.returncode
            entry['clean'] = clean_exit(label, entry)
        for handle in handles: handle.close()
        ros_log = run/(trial+'-ros.log')
        ros_child_error = ros_log.is_file() and 'process has died' in ros_log.read_text(errors='replace')
        if ros_child_error:
            exit_observations['ros']['clean'] = False
        clean = bool(exit_observations) and all(e['clean'] for e in exit_observations.values())
        (run/'process-exits.json').write_text(json.dumps(dict(
            clean=clean, ros_child_error=ros_child_error, processes=exit_observations), indent=2)+'\n')
    return result or int(not clean)


if __name__ == '__main__': raise SystemExit(main())
