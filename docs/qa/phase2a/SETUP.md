# Reproduce the Phase 2A lab session

Use Ubuntu 22.04 with ROS 2 Humble, the project's Gazebo Harmonic dependencies,
Micro XRCE-DDS Agent, and PX4 source/build at exact commit
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`. Keep the modern simulator separate
from physical firmware and the passive legacy profile. No firmware upgrade,
threshold relaxation or physical controller is needed for these tests.

## WSL run

From PowerShell at the repository root, with WSL user `hoang` (replace with your
unprivileged Linux user):

```powershell
cd C:\dev\drone_project
wsl -u root -e bash drone_project/simulation/tools/wsl_clock_session.sh `
  --user hoang -- python3 drone_project/simulation/tools/run_lab_validation.py `
  --output docs/qa/phase2a/evidence/new-campaign `
  --agent /var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent
```

The output directory must be new or empty. The runner creates a unique
`/var/tmp/drone-phase2a-*` Linux workspace; its path is retained in
`validation.json`. It generates firmware-matched messages instead of reusing
an unverified underlay. The Agent path above is the retained local v2.4.2 build;
replace it with your provisioned v2.4.2 binary. The selected path and binary
SHA256 are recorded. `MICRO_XRCE_AGENT` is also supported; if neither is set,
the old `$HOME/Micro-XRCE-DDS-Agent/build/MicroXRCEAgent` default remains.
Use `--px4 /path/to/PX4-Autopilot` if needed. The firmware revision guard stays unchanged.

Python 3.10, system pip, and the existing ROS/Gazebo Python bindings are required.
The runner creates a `--without-pip --system-site-packages` virtual environment
and uses system pip to place only pinned dependency wheels inside it. This
works without installing ensurepip or changing global packages. Wheel access
or a populated pip download cache is required. The final runtime uses
`pymavlink==2.4.50`, `fastcrc==0.5.0`, and `lxml==4.8.0`; user site packages
remain disabled, and a ROS-sourced import check runs before any SITL startup.

The root wrapper changes only WSL's temporary time-authority state. Tests run
unprivileged, on localhost domains 71 and 72 with a unique Gazebo partition.
Do not run another PX4 stack concurrently. Keep the host awake and avoid time
corrections, sleep/resume and VM snapshots during the measured session. The
wrapper restores prior timesyncd activity and the implicit-sync parameter when
the session ends; original conflicting defaults can therefore return afterward.
Do not interpret Windows or `timedatectl` synchronized flags alone as proof that
the measured contract passes.

To repeat the recorded final run without rebuilding unchanged code:

```powershell
wsl -u root -e bash drone_project/simulation/tools/wsl_clock_session.sh `
  --user hoang -- python3 drone_project/simulation/tools/run_lab_validation.py `
  --output docs/qa/phase2a/evidence/new-repeat `
  --reuse-workspace /var/tmp/drone-phase2a-w1w4qy6u `
  --reuse-evidence docs/qa/phase2a/evidence/campaign2 `
  --agent /var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent
```

Reuse refuses changed staged or current application inputs. It allows only the
orchestration script itself to differ, records its hash, rechecks installed
schemas, and reruns clock, dependency, ROS, target-coverage and SITL checks.
Current QA helper/test hashes are recorded separately in `validation.json`.
Use a fresh build if the retained workspace is unavailable or application inputs
changed. Never substitute cached ROS pass results for a current runtime check.

## Native Linux or dedicated VM

Configure a single time authority outside the test, then use the same runner
directly as an unprivileged user:

```bash
python3 drone_project/simulation/tools/run_lab_validation.py \
  --output docs/qa/phase2a/evidence/new-native-campaign
```

The runner still requires a passing clock preflight, continuous workload timing,
exact firmware/schema verification and executed target assertions. These
commands are reproducible setup instructions, not evidence that an untested
native host or VM is already validated.

## Acceptance and evidence

* `clock-preflight.json` and `clock-workload.json`: observed duration, 50 ms
  step/offset limits, sampling gaps and raw clock samples.
* `schema.json`, `source-hashes.json`: firmware, schema and source provenance.
* `ros-results.log`, `ros-raw.tar.gz`: actual test outcomes and xUnit/CTest logs.
* `target-coverage.json`: markers emitted only after target assertions complete.
* `sitl.json` plus per-trial directories: all five outcomes, including errors
  before release. Flight failure remains independent of environment qualification.
* `validation.json`: explicit component gates and overall result. A nonzero run
  can reflect unsafe SITL outcomes even when the clock and ROS checks pass.

Requalification is required after a kernel/WSL/Windows update, host clock change,
suspend/resume, firmware/schema change, or test-harness change affecting timing.
Do not change 50 ms drift, source-age, ACK or safety permissions to obtain a pass.
