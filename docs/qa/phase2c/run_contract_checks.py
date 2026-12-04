"""Clock-qualified isolated ROS contract checks against an explicitly selected build."""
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
import shutil

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'drone_project/simulation/tools'))
from run_lab_validation import qualified_workload_clock


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('tests', nargs='+')
    args = p.parse_args(); output = args.output.resolve()
    if output.exists(): p.error('Output must be new; preserve failed evidence')
    output.mkdir(parents=True)
    env = dict(os.environ, PYTHONNOUSERSITE='1', ROS_LOCALHOST_ONLY='1', ROS_DOMAIN_ID='75')
    report = {'workspace': str(args.workspace), 'source_revision': subprocess.check_output(
        ['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip(), 'tests': {}}
    (output/'source.patch').write_bytes(subprocess.check_output(['git','diff','--binary'], cwd=ROOT))
    report['source_hashes'] = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                               for name in args.tests}
    (output/'test-sources').mkdir()
    for name in args.tests: shutil.copy2(ROOT/name,output/'test-sources'/Path(name).name)
    probe = ROOT/'drone_project/simulation/tools/probe_clock.py'
    with (output/'clock-preflight.log').open('w') as log:
        result = subprocess.run([sys.executable,str(probe),'--seconds','60','--output',
                                 str(output/'clock-preflight.json')], stdout=log, stderr=subprocess.STDOUT)
    if result.returncode: raise RuntimeError('Clock preflight failed; ROS checks not started')
    log = (output/'clock-workload.log').open('w')
    monitor = subprocess.Popen([sys.executable,str(probe),'--seconds','3600','--output',
        str(output/'clock-workload.json')], stdout=log, stderr=subprocess.STDOUT)
    workload_start = time.monotonic()
    try:
        for name in args.tests:
            path = ROOT/name
            command = 'source /opt/ros/humble/setup.bash; source '+shlex.quote(
                str(args.workspace/'install/setup.bash'))+'; exec '+shlex.join([
                'launch_test',str(path),'--junit-xml',str(output/(path.stem+'.xml'))])
            with (output/(path.stem+'.log')).open('w') as handle:
                process = subprocess.Popen(['bash','-c',command], env=env, cwd=ROOT,
                    stdout=handle, stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    code = process.wait(timeout=150)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGTERM)
                    try: process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid,signal.SIGKILL);process.wait()
                    code = 124
            report['tests'][name] = code
        # Leave startup margin; the probe's own measured duration stays authoritative.
        while time.monotonic()-workload_start < 61:time.sleep(.1)
    finally:
        end = time.monotonic_ns(); alive = monitor.poll() is None
        if alive: monitor.send_signal(signal.SIGINT)
        monitor.wait(timeout=10); log.close()
        clock = json.loads((output/'clock-workload.json').read_text())
        # Short focused workloads need the same 60-second observation minimum.
        report['clock_qualified'] = qualified_workload_clock(clock, alive, end)
        (output/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
    return int(not report['clock_qualified'] or any(report['tests'].values()))


if __name__ == '__main__': raise SystemExit(main())
