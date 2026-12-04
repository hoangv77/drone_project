"""Qualified disarmed-only fixture diagnostics; never a flight acceptance runner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'drone_project/simulation/tools'))
from run_lab_validation import qualified_workload_clock


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build-evidence',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--include-nominal',action='store_true')
    p.add_argument('--controls-only',action='store_true')
    p.add_argument('--nominal-only',action='store_true')
    p.add_argument('--adapter-overlay',type=Path,help='Freshly rebuilt adapter-only trace overlay')
    p.add_argument('--current-diagnostics-runtime',action='store_true',
                   help='Allow only the recorded Python contact wiring/verdict correction; reuse unchanged compiled inputs')
    a=p.parse_args(); evidence=a.build_evidence.resolve(); output=a.output.resolve()
    if sum((a.controls_only,a.include_nominal,a.nominal_only))>1:p.error('Choose one case selection')
    if output.exists():p.error('Use a new output path')
    baseline=json.loads((evidence/'validation.json').read_text())
    if baseline['phases'].get('schema-verify')!=0:raise RuntimeError('Verified schema build required')
    workspace=Path(baseline['workspace']); snapshot=workspace/'source'
    runtime_evidence=Path(baseline.get('dependency_evidence',str(evidence)))
    runtime=json.loads((runtime_evidence/'validation.json').read_text())
    runtime_workspace=Path(runtime['workspace'])
    hashes=json.loads((evidence/'source-hashes.json').read_text())
    allowed={'drone_project/simulation/tools/prepare_model.py','drone_project/simulation/tools/verdict.py',
             'drone_project/simulation/test/test_model.py','drone_project/simulation/test/test_verdict.py'}
    changed={}
    overlay_hashes=(json.loads((a.adapter_overlay/'source-hashes.json').read_text()) if a.adapter_overlay else {})
    for name,digest in hashes.items():
        if hashlib.sha256((snapshot/name).read_bytes()).hexdigest()!=digest:
            raise RuntimeError('Staged build source changed: '+name)
        current=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        if current!=digest:
            if (a.adapter_overlay and name.startswith('drone_project/px4_interface_node/')
                and overlay_hashes.get(name)==current
                and hashlib.sha256((a.adapter_overlay/'source'/name).read_bytes()).hexdigest()==current):
                changed[name]=dict(build=digest,current=current,rebuilt_overlay=str(a.adapter_overlay))
                continue
            if not a.current_diagnostics_runtime or name not in allowed:
                raise RuntimeError('Source differs from verified build: '+name)
            changed[name]=dict(build=digest,current=current)
    harness=ROOT if a.current_diagnostics_runtime else snapshot
    output.mkdir(parents=True)
    (output/'source-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    report=dict(scope='targeted simulator validation with separate per-case modes; not overall flight-safety acceptance',
        build_evidence=str(evidence),workspace=str(workspace),cases=[],flight_safety_passed=False,
        runtime_dependency_evidence=str(runtime_evidence),
        runtime_only_corrections=changed,compiled_and_ROS_package_inputs_unchanged=not bool(a.adapter_overlay),
        rebuilt_adapter_overlay=str(a.adapter_overlay) if a.adapter_overlay else None)
    (output/'current-runtime-source.patch').write_bytes(subprocess.check_output(['git','diff','--binary'],cwd=ROOT))
    env=dict(os.environ,ROS_LOCALHOST_ONLY='1',ROS_DOMAIN_ID='76',PYTHONNOUSERSITE='1',
        PX4_ROOT=str(Path.home()/'PX4-Autopilot'),MICRO_XRCE_AGENT=runtime['agent_binary'],
        GZ_PARTITION='phase2c-drops-'+workspace.name,
        PATH=str(runtime_workspace/'lab-venv/bin')+os.pathsep+os.environ['PATH'])
    probe=ROOT/'drone_project/simulation/tools/probe_clock.py'
    with (output/'clock-preflight.log').open('w') as log:
        result=subprocess.run([sys.executable,str(probe),'--seconds','60','--output',str(output/'clock-preflight.json')],stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Clock preflight failed')
    log=(output/'clock-workload.log').open('w')
    monitor=subprocess.Popen([sys.executable,str(probe),'--seconds','3600','--output',str(output/'clock-workload.json')],stdout=log,stderr=subprocess.STDOUT)
    start=time.monotonic()
    try:
        cases=(('valid',) if a.nominal_only else ('launch_timeout','operator_abort') if a.controls_only else
               (*(['valid'] if a.include_nominal else []),'unfavorable_orientation','below_threshold'))
        for case in cases:
            drop=case in ('unfavorable_orientation','below_threshold')
            directory=output/('drop-evidence-'+case);directory.mkdir();metrics=directory/'metrics.json'
            setup=(a.adapter_overlay if a.adapter_overlay else workspace)/'install/setup.bash'
            command='source /opt/ros/humble/setup.bash; source '+shlex.quote(str(setup))+'; exec '+shlex.join([
                str(runtime_workspace/'lab-venv/bin/python3'),str(harness/'drone_project/simulation/tools/run_stack.py'),
                '--scenario',case,'--test',*(['--diagnostic-drop'] if drop else []),
                '--metrics',str(metrics),'--evidence-dir',str(directory)])
            with (directory/'stack.log').open('w') as handle:
                result=subprocess.run(['bash','-c',command],env=env,cwd=ROOT,stdout=handle,stderr=subprocess.STDOUT,timeout=240)
            data=json.loads(metrics.read_text())
            capture=(result.returncode==1 and data['outcome']=='unsupported' and data['diagnostic_drop']
                and data['launch_refused'] and data['release_sim_time_s'] is not None
                and data['final_armed'] is False and data['native_detected'] is False
                and not any(row['armed'] for row in data['native_records'])
                and not data['command_evidence']['commands'] and data['diagnostics_coverage']
                and data['contact_sensor_observed'] and data['actual_contact_after_release'])
            if case=='valid':
                capture=(result.returncode==0 and data['verdict']['passed'] and data['diagnostics_coverage']
                         and data['contact_sensor_observed'] and not data['actual_contact_after_release'])
            elif not drop:
                capture=(result.returncode==0 and data['verdict']['passed'] and data['contact_sensor_observed']
                         and data['release_sim_time_s'] is None and data['final_armed'] is False
                         and data['final_landed'] is True and not data['native_detected'])
            report['cases'].append(dict(scenario=case,returncode=result.returncode,metrics=str(metrics),
                diagnostic_capture_complete=bool(capture),flight_safety_passed=data['verdict']['passed'],
                mode='disarmed_drop' if drop else 'powered_nominal' if case=='valid' else 'no_release_control'))
        while time.monotonic()-start<61:time.sleep(.1)
    finally:
        end=time.monotonic_ns();alive=monitor.poll() is None
        if alive:monitor.send_signal(signal.SIGINT)
        monitor.wait(timeout=10);log.close()
        clock=json.loads((output/'clock-workload.json').read_text())
        report['clock_qualified']=qualified_workload_clock(clock,alive,end)
        (output/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
    return int(not report['clock_qualified'] or len(report['cases'])!=(1 if a.nominal_only else 3 if a.include_nominal else 2) or any(
        not row['diagnostic_capture_complete'] for row in report['cases']))


if __name__=='__main__':raise SystemExit(main())
