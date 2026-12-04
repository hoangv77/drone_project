"""Verify physical model/parameter structure against baseline, excluding named observation-only additions."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import types
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]


def canonical(element):
    return [element.tag,sorted(element.attrib.items()),(element.text or '').strip(),
            [canonical(child) for child in element]]


def physical(path):
    tree=ET.parse(path).getroot()
    for parent in tree.iter():
        for child in list(parent):
            if ((child.tag=='sensor' and child.get('name')=='body_contact') or
                (child.tag=='plugin' and child.get('name') in ('ThrowDiagnostics','gz::sim::systems::Contact'))):
                parent.remove(child)
    return hashlib.sha256(json.dumps(canonical(tree)).encode()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--px4',type=Path,default=Path.home()/'PX4-Autopilot');a=p.parse_args()
    relative='drone_project/simulation/tools/prepare_model.py';path=ROOT/relative
    baseline=types.ModuleType('baseline_prepare');baseline.__file__=str(path)
    source=subprocess.check_output(['git','show','c622991:'+relative],cwd=ROOT,text=True)
    exec(compile(source,str(path),'exec'),baseline.__dict__)
    spec=importlib.util.spec_from_file_location('current_prepare',path)
    current=importlib.util.module_from_spec(spec);spec.loader.exec_module(current)
    old_cases=json.loads(subprocess.check_output(['git','show','c622991:drone_project/simulation/config/scenarios.json'],cwd=ROOT,text=True))
    new_cases=json.loads((ROOT/'drone_project/simulation/config/scenarios.json').read_text())
    for case in old_cases:
        for field in ('height_m','velocity_enu_m_s','rpy_rad','release'):
            assert old_cases[case].get(field,True)==new_cases[case].get(field,True),(case,field)
    rows=[]
    with tempfile.TemporaryDirectory(prefix='phase2c-model-contract-') as tmp:
        for case in ('valid','unfavorable_orientation','below_threshold'):
            old=Path(tmp)/case/'baseline';new=Path(tmp)/case/'current'
            before=baseline.generate(a.px4,old,case);after=current.generate(a.px4,new,case)
            assert before==after,case+' model/force assumptions changed'
            assert (old/'px4.env').read_bytes()==(new/'px4.env').read_bytes(),case+' parameters changed'
            contracts={}
            for name in ('models/drone_phase6/model.sdf','worlds/throw_world.sdf'):
                expected=physical(old/name);observed=physical(new/name)
                assert expected==observed,(case,name)
                contracts[name]=observed
            rows.append(dict(scenario=case,physical_structure_sha256=contracts,
                             parameters_sha256=hashlib.sha256((new/'px4.env').read_bytes()).hexdigest()))
    result=dict(baseline='c622991',unchanged_physical_scenario_inputs=len(old_cases),cases=rows,
                excluded_observation_additions=['body_contact sensor','ThrowDiagnostics plugin','Contact reporting system'],
                dynamics_tuning=False)
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print('All 8 physical scenario inputs unchanged; 3 complete model/world/parameter contracts match baseline.')


if __name__=='__main__':main()
