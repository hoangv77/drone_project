from pathlib import Path
import json
import os
import signal
import subprocess
import sys
import time

repo = Path(__file__).resolve().parents[5]
out = repo/'docs/qa/p0_native/evidence'
probe = repo/'drone_project/simulation/tools/probe_clock.py'
scratch = repo/'.phase6/p0e'; scratch.mkdir(parents=True,exist_ok=True)
os.chdir(repo)
subprocess.run([sys.executable,str(probe),'--seconds','60','--output',str(out/'wrapped-idle-final.json')],check=True)
ready = scratch/'workload-final.ready'
monitor = subprocess.Popen([sys.executable,str(probe),'--seconds','3600','--output',str(out/'wrapped-workload-final.json'),'--ready-file',str(ready)])
try:
    deadline=time.monotonic()+5
    while not ready.exists():
        if monitor.poll() is not None or time.monotonic()>=deadline:
            raise RuntimeError('Clock monitor did not become ready')
        time.sleep(.01)
    result=subprocess.run(['unshare','--user','--map-root-user','--net','bash',str(out/'harness/fixtures-final.sh')])
    end=time.monotonic_ns(); alive=monitor.poll() is None
    time.sleep(.1)
finally:
    if monitor.poll() is None: monitor.send_signal(signal.SIGINT)
    monitor.wait(timeout=5)
sys.path.insert(0,str(probe.parent))
from run_lab_validation import qualified_workload_clock
clock=json.loads((out/'wrapped-workload-final.json').read_text())
report=dict(scope='Disconnected adapter fixtures only, no PX4/Agent/Gazebo or native timing qualification',
    fixture_returncode=result.returncode, workload_end_ns=end, monitor_alive_at_end=alive,
    clock_qualified=qualified_workload_clock(clock,alive,end))
(out/'wrapped-results-final.json').write_text(json.dumps(report,indent=2)+'\n')
sys.exit(int(result.returncode!=0 or not report['clock_qualified']))
