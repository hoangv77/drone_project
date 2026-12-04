"""Qualified Phase 2C validation, rebuilding the changed package with hash-verified dependencies."""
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

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'drone_project/simulation/tools'))
from run_lab_validation import PIN,TARGETS,current_target_coverage,qualified_workload_clock


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dependencies',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();dependencies=a.dependencies.resolve();output=a.output.resolve()
    if output.exists():p.error('Use new output; never overwrite evidence')
    original=json.loads((dependencies/'validation.json').read_text())
    old_ws=Path(original['workspace']);px4=Path.home()/'PX4-Autopilot'
    if original['phases'].get('schema-verify')!=0 or original['phases'].get('ros-results')!=0:
        raise RuntimeError('Qualified dependency build required')
    old_hashes=json.loads((dependencies/'source-hashes.json').read_text())
    dependency_inputs={name:sha for name,sha in old_hashes.items() if name.startswith((
        'drone_project/px4_interface_node/','drone_project/safety_monitor/')) or name in (
        'deployment/cm5/schema.py','drone_project/simulation/requirements-lab.txt')}
    for name,sha in dependency_inputs.items():
        if digest(ROOT/name)!=sha or digest(old_ws/'source'/name)!=sha:
            raise RuntimeError('Dependency source changed: '+name)
    actual=subprocess.check_output(['git','-C',str(px4),'rev-parse','HEAD'],text=True).strip()
    if actual!=PIN:raise RuntimeError('Pinned firmware required')
    agent=Path(original['agent_binary'])
    if digest(agent)!=original['agent_sha256']:raise RuntimeError('Agent changed')
    output.mkdir(parents=True);workspace=Path(tempfile.mkdtemp(prefix='drone-phase2c-final-',dir='/var/tmp'))
    snapshot=workspace/'source';snapshot.mkdir()
    paths=subprocess.check_output(['git','ls-files','-z','--','drone_project','deployment'],cwd=ROOT)
    paths+=subprocess.check_output(['git','ls-files','-z','--others','--exclude-standard','--','drone_project','deployment'],cwd=ROOT)
    for name in sorted(set(paths.decode().strip('\0').split('\0'))):
        if not name:continue
        source=ROOT/name
        if source.is_symlink() or not source.is_file():raise RuntimeError('Expected regular source file: '+name)
        target=snapshot/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy(source,target)
    hashes={path.relative_to(snapshot).as_posix():digest(path) for path in snapshot.rglob('*') if path.is_file()}
    (output/'source-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    (output/'source.patch').write_bytes(subprocess.check_output(['git','diff','--binary'],cwd=ROOT))
    report=dict(workspace=str(workspace),source_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        dependency_evidence=str(dependencies),verified_dependency_inputs=len(dependency_inputs),
        reused=['firmware-matched px4_msgs','unchanged adapter and safety binaries/tests','pinned Python runtime','DDS Agent'],
        phases={},flight_safety_passed=False,environment_validated=False)
    env=dict(os.environ,PATH=str(old_ws/'lab-venv/bin')+os.pathsep+os.environ['PATH'],VIRTUAL_ENV=str(old_ws/'lab-venv'),
             PYTHONNOUSERSITE='1',ROS_LOCALHOST_ONLY='1',ROS_DOMAIN_ID='77',PX4_ROOT=str(px4),
             MICRO_XRCE_AGENT=str(agent),PX4_COMPATIBILITY_PROFILE='modern_px4',CMAKE_BUILD_PARALLEL_LEVEL='4')
    def save():(output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    def phase(name,command):
        print('PHASE '+name,flush=True)
        with (output/(name+'.log')).open('w') as log:
            code=subprocess.run(command,cwd=workspace,env=env,stdout=log,stderr=subprocess.STDOUT).returncode
        report['phases'][name]=code;save();return code
    probe=ROOT/'drone_project/simulation/tools/probe_clock.py'
    if phase('clock-preflight',[sys.executable,str(probe),'--seconds','60','--output',str(output/'clock-preflight.json')]):
        raise RuntimeError('Clock preflight failed')
    monitor_log=(output/'clock-workload.log').open('w')
    monitor=subprocess.Popen([sys.executable,str(probe),'--seconds','3600','--output',str(output/'clock-workload.json')],stdout=monitor_log,stderr=subprocess.STDOUT)
    try:
        if phase('schema-verify',[sys.executable,str(snapshot/'deployment/cm5/schema.py'),'verify',str(old_ws),
            str(old_ws/'install'),'--profile','modern_px4','--firmware-commit',PIN]):raise RuntimeError('Reused schemas failed verification')
        shutil.copy(old_ws/'schema.json',output/'schema.json')
        ros='source /opt/ros/humble/setup.bash; source '+shlex.quote(str(old_ws/'install/setup.bash'))+'; '
        package=snapshot/'drone_project/state_machine_manager'
        if phase('build-state',['bash','-c',ros+'exec '+shlex.join(['colcon','build','--merge-install','--base-paths',str(package),
                '--packages-select','state_machine_manager'])]):raise RuntimeError('Affected package failed to build')
        ros+='source '+shlex.quote(str(workspace/'install/local_setup.bash'))+'; '
        phase('ros-tests',['bash','-c',ros+'exec '+shlex.join(['colcon','test','--merge-install','--base-paths',str(package),
            '--packages-select','state_machine_manager','--ctest-args','-j1'])])
        phase('ros-results',['bash','-c',ros+'exec colcon test-result --verbose'])
        with tarfile.open(output/'ros-raw.tar.gz','w:gz') as archive:
            for path in (workspace/'build').rglob('*'):
                if path.is_file() and path.suffix in ('.xml','.log'):archive.add(path,arcname=path.relative_to(workspace).as_posix())
        coverage=current_target_coverage(workspace/'build')
        required={name for name in TARGETS if not name.startswith('test_4')}
        report['required_state_markers']=len(required);report['state_targets_executed']=required<=set(coverage)
        (output/'target-coverage.json').write_text(json.dumps(list(coverage.values()),indent=2)+'\n')
        phase('simulation-unit',[sys.executable,'-m','unittest','discover','-s',str(snapshot/'drone_project/simulation/test'),'-v'])
        env.update(ROS_DOMAIN_ID='78',GZ_PARTITION='phase2c-final-'+workspace.name)
        phase('sitl-suite',['bash','-c',ros+'exec '+shlex.join([str(old_ws/'lab-venv/bin/python3'),
            str(snapshot/'drone_project/simulation/tools/run_suite.py'),'--cases','valid','unfavorable_orientation','below_threshold',
            'launch_timeout','operator_abort','--output',str(output/'sitl.json')])])
        trials=json.loads((output/'sitl.json').read_text())['trials']
        report['terminal_sources_fresh']=len(trials)==5 and all(t.get('terminal_telemetry_fresh') and t.get('terminal_mission_fresh') for t in trials)
        report['nominal_passed']=any(t['scenario']=='valid' and t['passed'] for t in trials)
        report['flight_safety_passed']=report['phases']['sitl-suite']==0
    except Exception as error:report['error']=str(error)
    finally:
        end=time.monotonic_ns();alive=monitor.poll() is None
        if alive:monitor.send_signal(signal.SIGINT)
        monitor.wait(timeout=10);monitor_log.close()
        clock=json.loads((output/'clock-workload.json').read_text())
        report['clock_qualified']=qualified_workload_clock(clock,alive,end)
        report['environment_validated']=bool(report['clock_qualified'] and report['phases'].get('ros-results')==0
            and report.get('state_targets_executed') and report.get('terminal_sources_fresh'))
        save()
    print(json.dumps(report,indent=2),flush=True)
    return int(not report['environment_validated'] or not report['flight_safety_passed'] or report['phases'].get('simulation-unit')!=0)


if __name__=='__main__':raise SystemExit(main())
