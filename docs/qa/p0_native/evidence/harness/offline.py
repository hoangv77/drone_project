from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

repo = Path(__file__).resolve().parents[5]
out = repo/'docs/qa/p0_native/evidence'
os.chdir(repo)
results = {}

def run(name, argv, cwd=repo, env=None):
    with (out/(name+'.txt')).open('x') as log:
        result = subprocess.run(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
    results[name] = result.returncode
    print(name, result.returncode, flush=True)

# The first simulation execution passed before the WSL Git worktree-path failure.
prior = out/'offline-simulation.txt'
if not prior.read_text().rstrip().endswith('OK'):
    raise RuntimeError('Prior simulation run did not pass')
results['offline-simulation'] = 0
with tempfile.TemporaryDirectory(prefix='p0e-canonical-') as scratch:
    archive_bytes = (repo/'.phase6/p0e/historical.tar').read_bytes()
    subprocess.run(['tar','-x','-C',scratch], input=archive_bytes, check=True)
    run('retained-evidence', ['python3','-m','unittest','discover','-s','docs/qa/phase2d','-v'], cwd=scratch)
    run('historical-clock-replay', ['python3','docs/qa/phase2c/clock_replay.py','--output',str(out/'historical-clock-replay.json')], cwd=scratch)
run('syntax', ['python3','-m','compileall','-q','drone_project/simulation/tools','drone_project/simulation/test','docs/qa/phase2d'])
# Expected refusal on WSL is a negative prerequisite check, not native success.
run('native-prerequisites-wsl', ['python3','drone_project/simulation/tools/check_native_prerequisites.py',
    '--px4-root','/home/hoang/PX4-Autopilot', '--agent','/var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent',
    '--agent-cmake-cache','/var/tmp/drone-phase7-agent-final/build/CMakeCache.txt',
    '--expected-agent-sha256','40168f047e431242c316f9f85a2beef82faef97afaa990c63ccc355fe10e0e46',
    '--expected-px4-sha256','c1c03b8cb0fa24ffa9456da4a16f83619a53a0b2208cc2b6c4df937dfc08e420',
    '--replay-python','/var/tmp/drone-phase2a-w1w4qy6u/lab-venv/bin/python',
    '--output',str(out/'native-prerequisites-wsl.json')])
(out/'offline-results.json').write_text(json.dumps(results,indent=2)+'\n')
sys.exit(int(any(code != (2 if name == 'native-prerequisites-wsl' else 0) for name,code in results.items())))
