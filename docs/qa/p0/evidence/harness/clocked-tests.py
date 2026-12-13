import json
from pathlib import Path
import signal
import subprocess
import sys
import time

repo = Path('/mnt/c/dev/drone_project')
out = repo / 'docs/qa/p0/evidence'
probe = repo / 'drone_project/simulation/tools/probe_clock.py'
subprocess.run([sys.executable, str(probe), '--seconds', '60', '--output',
                str(out/'wsl-wrapped-idle-final.json')], check=True)
ready = repo / '.phase6/p0/workload-final.ready'
monitor = subprocess.Popen([sys.executable, str(probe), '--seconds', '3600',
                           '--output', str(out/'wsl-wrapped-workload-final.json'),
                           '--ready-file', str(ready)])
try:
    deadline = time.monotonic()+5
    while not ready.exists():
        if monitor.poll() is not None or time.monotonic() >= deadline:
            raise RuntimeError('Clock probe did not start')
        time.sleep(.01)
    result = subprocess.run(['unshare', '--user', '--map-root-user', '--net',
                             'bash', str(repo/'.phase6/p0/test-wrapped.sh')])
    end = time.monotonic_ns()
    alive = monitor.poll() is None
    time.sleep(.1)
finally:
    if monitor.poll() is None:
        monitor.send_signal(signal.SIGINT)
    monitor.wait(timeout=5)
sys.path.insert(0, str(probe.parent))
from run_lab_validation import qualified_workload_clock
clock = json.loads((out/'wsl-wrapped-workload-final.json').read_text())
report = dict(scope='Disconnected ROS fixtures only; no PX4/Agent/Gazebo mapping or flight qualification',
              test_returncode=result.returncode, monitor_alive_at_end=alive,
              workload_end_ns=end,
              clock_qualified=qualified_workload_clock(clock, alive, end))
(out/'wrapped-tests-final.json').write_text(json.dumps(report, indent=2)+'\n')
sys.exit(int(result.returncode != 0 or not report['clock_qualified']))
