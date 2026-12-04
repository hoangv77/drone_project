"""Bind final evidence to unchanged firmware/dependencies and explicitly rebuilt code."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess

ROOT=Path(__file__).resolve().parents[3]
EVIDENCE=ROOT/'docs/qa/phase2c/evidence'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    original=json.loads((EVIDENCE/'qualified-campaign/validation.json').read_text())
    final=json.loads((EVIDENCE/'final-qualified/validation.json').read_text())
    overlay=Path('/var/tmp/drone-phase2c-adapter-trace')
    hashes=json.loads((EVIDENCE/'final-qualified/source-hashes.json').read_text())
    changes={name for name,digest in hashes.items() if sha(ROOT/name)!=digest}
    assert changes=={'drone_project/px4_interface_node/src/px4_interface_node.cpp'},changes
    overlay_hashes=json.loads((overlay/'source-hashes.json').read_text())
    assert all(sha(ROOT/name)==digest and sha(overlay/'source'/name)==digest for name,digest in overlay_hashes.items())
    profile=(overlay/'build/px4_interface_node/compatibility_profile').read_text().strip()
    assert profile=='modern_px4'
    px4=Path.home()/'PX4-Autopilot'
    firmware=subprocess.check_output(['git','-C',str(px4),'rev-parse','HEAD'],text=True).strip()
    status=subprocess.check_output(['git','-C',str(px4),'status','--porcelain'],text=True)
    assert firmware=='97a3c7f01793e2b0b9e5a30425b8e88e69741f27' and not status
    binaries=[px4/'build/px4_sitl_default/bin/px4',Path(original['agent_binary']),
        Path(final['workspace'])/'install/lib/state_machine_manager/throw_launch_manager',
        overlay/'install/lib/px4_interface_node/px4_interface_node',
        Path(original['workspace'])/'install/lib/safety_monitor/safety_monitor',
        ROOT/'.phase6/gz-build/libThrowRelease.so',ROOT/'.phase6/gz-build/libThrowDiagnostics.so']
    result=dict(firmware_revision=firmware,firmware_tracked_tree_clean=True,profile=profile,
        baseline_revision='c622991',branch=subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip(),
        unchanged_final_source_inputs=len(hashes)-len(changes),rebuilt_adapter_inputs=len(overlay_hashes),
        final_source_delta=list(changes),binaries_sha256={str(path):sha(path) for path in binaries},
        kernel=platform.uname()._asdict(),versions=subprocess.check_output([
            'dpkg-query','-W','-f=${Package} ${Version}\n','libgz-sim8','libgz-sensors8','ros-humble-rclcpp'],text=True),
        clock_restored=dict(timesync_implicit=Path('/sys/module/hv_utils/parameters/timesync_implicit').read_text().strip(),
                            guest_ntp=subprocess.check_output(['systemctl','is-active','systemd-timesyncd'],text=True).strip()))
    (EVIDENCE/'FINAL_PROVENANCE.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Bound final source/trace overlay and',len(binaries),'binaries; pinned firmware remains clean.')


if __name__=='__main__':main()
