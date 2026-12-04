# Reproduce Phase 2B

Use the dependencies and host-authority WSL configuration documented in
[Phase 2A setup](../phase2a/SETUP.md). PX4 remains pinned to
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`; Agent v2.4.2 binary SHA256
`40168f047e431242c316f9f85a2beef82faef97afaa990c63ccc355fe10e0e46`.
No physical controller participates. Keep the host awake; do not run concurrent
PX4 stacks. Suspend/resume and time-authority changes invalidate qualification.

## Full qualified workflow

From PowerShell in `C:\dev\drone_project`:

```powershell
wsl -u root -e bash drone_project/simulation/tools/wsl_clock_session.sh `
  --user hoang -- python3 /mnt/c/dev/drone_project/drone_project/simulation/tools/run_lab_validation.py `
  --output /mnt/c/dev/drone_project/docs/qa/phase2b/evidence/new-campaign `
  --agent /var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent
```

Replace the user/Agent path with a provisioned equivalent. Output must be new.
The runner records a fresh Linux source snapshot, hashes, schema verification,
build, ROS tests and raw XML, target assertions, simulation unit tests, all five
SITL trials, and clock measurements before and throughout the workload. Root is
used only by the wrapper to select one temporary clock authority; tests run as
the unprivileged user. The wrapper restores prior settings afterward.

The runner now requires ten uninterrupted seconds of fresh healthy LOITER
readiness before starting the ordinary guarded mission. A failing check or
observation gap resets qualification. This is a modern SITL startup wait, not
permission to skip PX4 preflight. Model physics, native calibration, and all
application command checks remain unchanged. The wait has a 90-second deadline.
The SITL coordinator additionally waits for the ARM service/state handoff to
settle before native arming confirmation; it retains the existing 2.5-second
handoff bound and never clears an uncertain command.

A nonzero workflow exit must be inspected: unsafe scenario outcomes remain
failures even when clock and ROS qualification pass. In particular, armed FAULT
or accepted LAND without a safe terminal state cannot qualify flight safety.

## Read-only root-cause replay

With `pyulog` and `numpy` installed in an analysis-only Python environment:

```bash
python3 docs/qa/phase2b/analyze_height.py \
  'docs/qa/phase2a/evidence/campaign5/sitl-evidence-*/**/*.ulg' \
  'docs/qa/phase2b/evidence/native-probe/**/*.ulg' \
  > /tmp/height-analysis.json
python3 docs/qa/phase2b/analyze_flight.py docs/qa/phase2b/evidence/new-campaign \
  --output /tmp/flight-analysis.json
```

Extract archived evidence into a separate directory when raw trials are not
present. These decoders cannot authorize commands. Do not compare ROS receipt,
Gazebo simulated, and PX4 native timestamps by subtraction without alignment.

`run_native_probe.sh` is a recorded diagnostic tied to the retained Phase 2A
workspace, not the corrected acceptance workflow. It starts an unchanged stack,
requests ordinary guarded preflight, observes native health beyond the early
failure, never releases the model, and requests normal abort if arming occurs.
Run it through `wsl_clock_session.sh`. Change its output path for any repeat to
avoid overwriting the original trace. `run_additional_tests.sh` likewise records
a standalone current-source interface test against that unchanged application
build; use a clock wrapper when running it independently.

## Evidence interpretation

`PREFLIGHT_ROOT_CAUSE.md` was committed before the startup correction. Retain
failed trials, not just passing attempts. `validation.json` qualifies the measured
session only. `target-coverage.json` must contain completed assertions for
preflight rejection, airborne LAND rejection, missing/delayed LAND ACKs, expired
attitude, uncertain ARM response, and asynchronous ARM pending-state handoff.
Native throw lockdown/unlock, release,
motor output, independent pose, mission state, and terminal freshness must all
be inspected for the nominal claim. Mechanical wings are assumed manually
deployed and latched; no software deployment or latch sensing is implemented.

## Completion review and archive verification

The recovered original request is [PROMPT.md](PROMPT.md). Its requirement mapping
is [REQUIREMENTS.md](REQUIREMENTS.md); consolidated findings are [REPORT.md](REPORT.md),
[TEST_RESULTS.md](TEST_RESULTS.md) and [RECOVERY_FINDINGS.md](RECOVERY_FINDINGS.md).
`completion-campaign` is the fresh December 3 repeat; `campaign1` and `campaign2`
are preserved from the interrupted original chat. Failed trials are retained.

Decode ULogs in a separate analysis environment with `pyulog` and `numpy`:

```bash
python3 docs/qa/phase2b/analyze_flight.py docs/qa/phase2b/evidence/completion-campaign \
  --output /tmp/completion-flight-analysis.json
python3 docs/qa/phase2b/summarize_campaign.py docs/qa/phase2b/evidence/completion-campaign \
  --analysis /tmp/completion-flight-analysis.json --output /tmp/completion-review.json
```

The first decoder includes native DDS timesync mapping records. The second
compares ROS-observed ACK source timestamps with logged request wall times as
diagnostic evidence only. Nearby ACKs have no wire transaction ID and this
comparison cannot authorize commands or replace adapter correlation checks.

After a campaign exits, `archive_evidence.py` creates `raw-evidence.tar.gz` and
`RAW_MANIFEST.json`, reads back and verifies every member, then compacts only
the review copies of large trace arrays. It refuses to overwrite an archive.
The manifest hashes describe the original, unabridged archived files; compacted
review JSON deliberately has different bytes. The live raw trial trees are kept.
To replay from the archive, extract into a **new separate directory**, preserving
all members rather than overwriting review summaries. For example:

```bash
mkdir /tmp/phase2b-replay
tar -xzf docs/qa/phase2b/evidence/raw-evidence.tar.gz -C /tmp/phase2b-replay
python3 docs/qa/phase2b/analyze_flight.py /tmp/phase2b-replay/completion-campaign \
  --output /tmp/replayed-flight-analysis.json
```
