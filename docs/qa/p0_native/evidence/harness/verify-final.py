from pathlib import Path
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
repo=Path(__file__).resolve().parents[5]
out=repo/'docs/qa/p0_native/evidence'
os.chdir(repo)
with (out/'offline-simulation-final.txt').open('x') as log:
    result=subprocess.run(['/var/tmp/drone-phase2a-w1w4qy6u/lab-venv/bin/python','-m','unittest','discover','-s','drone_project/simulation/test','-v'],stdout=log,stderr=subprocess.STDOUT)
sys.path.insert(0,str(repo/'drone_project/simulation/tools'))
from probe_clock import summarize
checks={}
for name in ('wrapped-idle-final.json','wrapped-workload-final.json'):
    clock=json.loads((out/name).read_text())
    replay=summarize(clock['samples'],clock['start_monotonic_ns'],clock['start_wall_ns'],clock['duration_s'])
    checks[name]=dict(exact_raw_replay_matches=all(clock[k]==v for k,v in replay.items()),
        observed_duration_s=clock['observed_duration_s'],passed_limits=clock['passed'],
        maximum_step_ms=1000*clock['maximum_absolute_step_s'],
        maximum_change_ms=1000*clock['maximum_absolute_offset_change_s'],
        maximum_gap_ms=1000*clock['maximum_sampling_gap_s'])
for name in ('modern_px4','legacy_1_14_passive'):
    cases=list(ET.parse(out/('adapter-'+name+'.xml')).getroot().iter('testcase'))
    checks[name]=dict(leaf_cases=len(cases),failures=sum(c.find('failure') is not None or c.find('error') is not None for c in cases),skips=sum(c.find('skipped') is not None for c in cases))
checks['offline_returncode']=result.returncode
(out/'verification-summary.json').write_text(json.dumps(checks,indent=2)+'\n')
print(json.dumps(checks,indent=2))
raise SystemExit(result.returncode)
