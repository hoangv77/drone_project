from pathlib import Path
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET

repo = Path('/mnt/c/dev/drone_project')
out = repo / 'docs/qa/p0/evidence'
results = {}
for profile in ('modern_px4', 'legacy_1_14_passive'):
    totals = dict(tests=0, failures=0, errors=0, skipped=0)
    files = []
    for package in ('px4_interface_node', 'safety_monitor', 'state_machine_manager'):
        root = Path('/home/hoang/drone-px4-compat-20261117') / profile / 'build' / package
        for path in sorted((root/'test_results'/package).glob('*.xml')):
            target = out / 'ros-xml' / profile / package / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            tree = ET.parse(path).getroot()
            cases = list(tree.iter('testcase'))
            counts = dict(tests=len(cases), failures=sum(c.find('failure') is not None for c in cases),
                          errors=sum(c.find('error') is not None for c in cases),
                          skipped=sum(c.find('skipped') is not None for c in cases))
            files.append(dict(path=str(target.relative_to(out)), **counts))
            for key in totals:
                totals[key] += counts[key]
    results[profile] = dict(totals=totals, files=files)
(out/'ros-results.json').write_text(json.dumps(results, indent=2)+'\n')
for profile, result in results.items():
    print(profile, result['totals'])
