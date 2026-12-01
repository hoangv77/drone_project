# Phase 1 executed checks

Baseline `a3a0ca8d5c89db4a47b08f0bfc1ab1adf0173945`, branch
`codex/phase1-throw-safety`. Local run: November 30, 2026, America/Chicago.
The overall release gate **fails**. No physical controller was connected or
modified by this task. All simulator commands used `modern_px4` and dedicated localhost DDS
domains; the legacy check used a mock peer and an existing passive binary.

## Build check

Current `px4_interface_node`, `safety_monitor`, and `state_machine_manager`
compiled successfully in `.phase6/phase1`, using the existing pinned modern
`px4_msgs` underlay from `/var/tmp/drone-phase7-ros-final/release/install` and
ROS 2 Humble. Build duration approximately five minutes. CMake/make reported
future file timestamps and clock skew. [Build log](evidence/build.log).

An initial underlay lookup using only the phase85 local setup failed to locate
`px4_msgs`; the pinned message underlay above resolved that build prerequisite.
No schema or firmware was modified to get a build.
The initial failed build and both ROS runs' underlying colcon logs are retained
in [raw colcon logs](evidence/colcon_raw_logs.tar.gz).

## Simulation unit and runner check

**20 tests passed, zero skips in the final WSL run**, including model generation
against the installed pinned PX4 source. [Final log](evidence/simulation-final-tests.log).
The earlier 18-test run is also retained in [its log](evidence/simulation-tests.log).
Windows Python 3.14 also passed 19 and skipped the PX4-source-dependent model
test because the Linux source tree is unavailable under Windows paths.

Coverage includes missing/NO_ACK/rejected/timed-out command evidence; duplicate
responses and pending retries; state mismatches; stale/frozen/future aggregate
stamps; latched contact after pose loss; incomplete truth coverage; unsafe
terminal states; process-zero with unsafe or absent metrics; wrong scenario
identity; and persistence of stdout/stderr/metrics for failed trials.
The final run additionally covers a late FAULT overriding latched stabilization,
and a hung scenario deadline signaling owned processes before waiting for them.

[Synthetic baseline comparison](evidence/baseline-verdict-comparison.json)
shows that main's verdict accepted otherwise nominal metric fixtures without
the newly required command, mission, pending-command, failsafe and truth-coverage
evidence; the hardened verdict rejects them. These are synthetic QA fixtures,
not executed flights or proof of the cause of historical impacts.

## Deterministic C++ core check

**60 checks passed** on both ROS runs: 37 mission-machine and 23 safety-policy
checks, zero failures. See the xUnit summaries and archives below. No mission
core or safety policy was changed.

## ROS integration check

**Failed on both attempts.** The first run executed packages sequentially while
SITL startup ran on a different domain. The second used CTest `-j1`, sequential
packages and no Gazebo/SITL process. Results:

| Attempt | Underlying child xUnit | Colcon report, including wrapper tests |
|---|---|---|
| First run | 130 tests, 39 reported failures, zero errors | 136 tests, 43 failures, zero errors/skips |
| Isolated rerun | 130 tests, 34 reported failures, zero errors | 136 tests, 38 failures, zero errors/skips |

Colcon includes wrapper failures in addition to child assertions. Some launch
tests also report setup/teardown failures for the same test case; these counts
are not independent fault counts. Retained evidence:

* [First log](evidence/ros-tests.log), [detailed results](evidence/ros-test-results.log),
  [xUnit summary](evidence/ros-first-run-summary.json), [raw xUnit](evidence/ros-first-run-xml.tar.gz).
* [Isolated log](evidence/ros-isolated-rerun.log), [detailed results](evidence/ros-isolated-results.log),
  [xUnit summary](evidence/ros-isolated-summary.json), [raw xUnit](evidence/ros-isolated-xml.tar.gz).

Adapter failures include `System clock changed during command`, authorization
denial and stale-source waits. Mission and Throw fixtures fail start/arming
prerequisites with missing/stale drone telemetry. Safety pipeline checks time
out awaiting expected source/permission states. The new rejected-airborne-LAND
regression and expired-attitude regression are present but **did not reach their
target states**; they remain unvalidated in this environment. No fixture or
production safety threshold was relaxed to obtain a pass.

## Clock check

**Failed the existing timing contract.** A 60-second read-only probe recorded
24 wall-versus-monotonic steps above the adapter's 50 ms limit, maximum absolute
step **6.4747 s**, with Gazebo stopped.
[Samples](evidence/clock-probe.json). This confirms an environmental clock
discontinuity that can invalidate source ages, watermarks and command
transactions. It does not establish the sole cause of every failed assertion.
No system clock, PX4 time synchronization, or safety freshness limit was changed.

```bash
python3 drone_project/simulation/tools/probe_clock.py \
  --seconds 60 --output docs/qa/phase1/evidence/clock-probe.json
```

## Legacy profile and deployment check

**Three checks passed** against the existing compiled legacy binary: two active
mock-peer tests and one clean-shutdown check. They check telemetry, command
denial despite `read_only=false`/`sitl_commands=true` overrides, and runtime
profile mismatch rejection. [Log](evidence/legacy-passive-tests.log).
This is not a new legacy build, hardware test, or firmware change.

Deployment/profile unit suite: **24 tests, 20 passed, four skipped** for opt-in
ROS/systemd prerequisites. [Log](evidence/deployment-tests.log). The explicit
legacy ROS check above runs independently of those skips. ARM64/onboard systemd
and physical PX4 1.14.3 validation were not performed.

## Historical flight-safety replay

**Three of three unsafe armed FAULTs fail acceptance**, preserving their original
zero process exits as historical evidence. Two inverted cases have first
body-origin z <0.05 m at +0.692 simulated seconds; all three log three recovery
confirmations and end armed. Missing evidence stays unknown.
[Replay](evidence/historical_replay.json), [raw logs/metrics](evidence/historical_raw.tar.gz).

```bash
python3 drone_project/simulation/tools/replay_history.py \
  --source /var/tmp/drone-audit-sitl.GSFXVlzE/.phase6/sim \
  --output docs/qa/phase1/evidence
```

## Fresh SITL check

**Five attempted scenarios, zero accepted; all exited 1 before release.**
The model, parameters and firmware pin were unchanged. Raw terminal flags were
disarmed/landed in all five, but several lacked fresh terminal source evidence;
those flags are not promoted to a verified safety outcome.

| Scenario | Observation | Flight coverage |
|---|---|---|
| valid | Aborted on GNSS permission loss before any coordinator command dispatch | No release |
| unfavorable_orientation | Preflight service rejected before dispatch; later readiness/source deadline | No release; adverse orientation not exercised |
| below_threshold | RUN_PREFLIGHT_CHECKS confirmed; subsequent LOITER ACK timeout; ABORTED | No release; threshold behavior not exercised |
| launch_timeout | Preflight service authorization denied, then ABORTED | Armed waiting timeout not reached |
| operator_abort | Preflight service authorization denied and outcome deadline | Armed operator-abort path not reached |

[Suite metrics](evidence/sitl.json), [suite output](evidence/sitl-suite.log),
[command classification from retained logs](evidence/command-classifications.json).
The checked-in suite summary omits large sample arrays; the raw archive retains
the original full suite JSON and all per-trial sample arrays.
The final parser labels REJECTED with NO_ACK `rejected_before_dispatch`;
original trial metrics used the earlier generic `missing_terminal_ack` label.
Both fail. The original trial files are retained unchanged in the raw archive.
The live suite preceded the final harness-only terminal-classification and
deadline-teardown refinements; those refinements passed the final unit run and
syntax checks, but were not followed by another live flight campaign.

Before the LF checkout correction, five additional startup attempts failed on
`set: pipefail\r: invalid option name`. These are separately preserved in
[startup failures](evidence/sitl-startup-failures.json) and
[startup output](evidence/sitl-startup-failures.log). They are not counted as
flight coverage or discarded.

[Fresh raw archive](evidence/fresh_sitl_raw.tar.gz) contains all ten attempts'
available child logs, stdout/stderr, metrics, generated parameter environments,
model reports and PX4 ULogs. [SHA256 manifest](evidence/fresh_sitl_manifest.json).
Live directories remain at the `evidence_directory` paths in the reports and
are ignored by Git to avoid checking generated mesh/runtime duplicates into
source control. Archive paths are relative for portable review.

Reproduction from the repository in WSL with the pinned dependencies installed:

```bash
source /opt/ros/humble/setup.bash
source /var/tmp/drone-phase7-ros-final/release/install/local_setup.bash
source .phase6/phase1/install/local_setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=74 GZ_PARTITION=phase1-safety
export PX4_COMPATIBILITY_PROFILE=modern_px4
python3 -m unittest discover -s drone_project/simulation/test -v
python3 drone_project/simulation/tools/run_suite.py \
  --cases valid unfavorable_orientation below_threshold launch_timeout operator_abort \
  --output docs/qa/phase1/evidence/sitl.json
```

## Remaining validation

Repeat integration and SITL in a stable-clock isolated lab with the same source
and model hashes. Require the new LAND-rejection and stale-attitude assertions
to reach their target states, plus end-to-end nominal stabilization and safe
recovery under each supported condition. Then implement the explicitly marked
planned fault injectors/seed controls in the expanded matrix. These results do
not close the historical recovery failure or authorize physical throw launch.
