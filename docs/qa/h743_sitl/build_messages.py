#!/usr/bin/env python3
"""Build only the exact stable messages offline; never reuse a foreign overlay."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'drone_project/simulation/tools'))
from baseline_env import selected, verify_messages
from prepare_px4_msgs import stage

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--firmware-git', type=Path, required=True)
p.add_argument('--messages-git', type=Path, required=True)
p.add_argument('--workspace', type=Path, required=True)
a = p.parse_args()
work = a.workspace.resolve(); work.mkdir(parents=True, exist_ok=False)
pins = selected('h743')
report = dict(passed=False, flight_qualified=False, phases={}, commits={})
try:
    for label, repo, paths in [('px4', a.firmware_git, ['msg', 'srv']),
                               ('px4_msgs', a.messages_git, ['.'])]:
        revision = pins[label]['commit']
        actual = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', revision+'^{commit}'], text=True).strip()
        if actual != revision:
            raise RuntimeError('Unexpected source revision')
        report['commits'][label] = revision
        target = work/label; target.mkdir()
        archive = subprocess.check_output(['git', '-C', str(repo), 'archive', revision, *paths])
        subprocess.run(['tar', '-xf', '-', '-C', str(target)], input=archive, check=True)
    report['schemas'] = verify_messages(work/'px4', work/'px4_msgs')
    stage(work/'px4', work/'px4_msgs', work/'generated')
    with (work/'build.log').open('w') as log:
        result = subprocess.run(['bash', '-ec', 'source /opt/ros/humble/setup.bash; '
            'exec colcon build --merge-install --base-paths generated'], cwd=work,
            env=dict(os.environ, CMAKE_BUILD_PARALLEL_LEVEL='2', PYTHONNOUSERSITE='1'),
            stdout=log, stderr=subprocess.STDOUT)
    report['phases']['colcon-build-px4_msgs'] = result.returncode
    report['passed'] = result.returncode == 0
except Exception as error:
    report['error'] = str(error)
finally:
    (work/'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k != 'schemas'}, indent=2))
raise SystemExit(int(not report['passed']))
