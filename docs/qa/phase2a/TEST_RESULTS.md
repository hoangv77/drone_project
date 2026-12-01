# Phase 2A executed test matrix

Base `65fe14dcc1f8b346fff364e12b36a168b3e1edc3`, branch
`codex/phase2a-stable-sitl`. Executed November 30, 2026, America/Chicago.

**The final measured lab environment passes its qualification gates. Flight
acceptance fails.** This qualification covers the recorded clock window,
ROS integration/target assertions, and fresh PX4 terminal sources. It does not
validate absolute UTC, suspend/resume, default WSL settings, an untested native
Linux/VM host, airborne recovery, or physical flight readiness.

## Clock checks

| Run | Actual observed window | Maximum wall/steady step | >50 ms steps | Result |
|---|---:|---:|---:|---|
| Original dual authority | 60 s | 6.4236 s | 24 | FAIL |
| Guest NTP with implicit samples disabled | 60 s | 6.5021 s | 2 | FAIL |
| Host-only idle | 60 s | 15.742 µs | 0 | PASS, idle only |
| Clean build + first ROS campaign | 380.82 s workload | 0.4534 ms | 0 | PASS timing |
| First isolated-runtime campaign | 252.96 s workload | 0.1513 ms | 0 | PASS timing |
| Final qualified repeat | 226.47 s workload | 0.0569 ms | 0 | PASS timing |

The final campaign also passed a separate 60.02 s preflight clock gate. Maximum
cumulative wall/steady offset change during its workload was 0.0605 ms;
maximum sampling gap 50.91 ms; zero monotonic regressions. The 50 ms requirement
was not relaxed. New cumulative-offset checks also reject many small steps
that exceed the limit together. Sampling gaps over 200 ms invalidate measurement.

Evidence: [initial probe](evidence/clock-tsc-idle.json),
[rejected guest-NTP candidate](evidence/clock-single-authority-idle.json),
[host-only idle](evidence/clock-host-authority-idle.json),
[final preflight](evidence/campaign5/clock-preflight.json),
[final workload](evidence/campaign5/clock-workload.json).
Compact JSON retains summaries; full samples are in the raw archive.

## Controlled integration checks

| Configuration / source | Reported result | Interpretation |
|---|---|---|
| Phase 1 isolated baseline | 136 checks, 38 reported failures | 30 serialized failure elements across 26 methods, four counter overcounts and four wrappers |
| Unchanged binaries/tests, guest-NTP candidate | 136 checks, two failures | One safety assertion and its wrapper; timing candidate still fails |
| Unchanged binaries/tests, host authority | 136 checks, six failures | Five Throw setup failures plus wrapper; exposed stale mock handoff |
| Fresh firmware-matched build, corrected fixture | 138 checks, zero failures/errors/skips | All original failing methods pass; all target markers execute |
| Pinned virtual environment, verified reused build | 138 checks, zero failures/errors/skips | Repeated pass after runtime/dependency change |
| Final current-run / full-clock-coverage repeat | 138 checks, zero failures/errors/skips | Same application/model inputs, stricter evidence qualification |

The final child xUnit total is 131: 60 deterministic C++ checks and 71 ROS
integration checks. Seven CTest wrappers bring the colcon report to 138;
these are not 138 independent flight experiments.

[Full Phase 1 failure inventory](evidence/phase1-failure-inventory.json),
[unchanged guest-NTP control](evidence/ros-baseline-single-authority-results.log),
[unchanged host control](evidence/ros-baseline-host-authority-results.log),
[clean corrected ROS result](evidence/campaign2/ros-results.log),
[final ROS result](evidence/campaign5/ros-results.log),
[final raw xUnit/CTest archive](evidence/campaign5/ros-raw.tar.gz).

## Targeted integration assertions

All four target markers appear **after** their assertions pass in the final
run. State transitions are scoped to the current test rather than reused from
previous tests. [Target evidence](evidence/campaign5/target-coverage.json).
Only the current CTest TAG's passed results can supply markers. The clock
monitor stayed alive until workload completion, and the final sample meets
the 200 ms end-coverage bound; earlier results or an exited monitor cannot qualify.

| Target | Verified prerequisites and assertions | Result |
|---|---|---|
| Command rejection | Fresh start, PREFLIGHT command actually requested/rejected, ABORTED, no ARM | PASS |
| Airborne LAND rejection | Verified preflight/LOITER/ARM sequence, fresh ARMED_WAITING, THROW_LAUNCH, STABILIZE; exactly three LAND attempts; terminal FAULT classified failed; armed state retained, no forced disarm | PASS contract test; FAULT is not flight success |
| Expired attitude | Verified arming and STABILIZE; attitude publication stops; remains STABILIZE after one-second completion window | PASS; does not cover advancing old source stamps |
| Uncertain response | Mock armed state appears, ARM reply withheld; 9-second uncertainty path reaches RECOVERY; reset denied, no ARM retry/disarm while pending; late reply reconciles to safe ground ABORTED | PASS; permanently lost reply recovery remains unresolved |

## Build, schema and QA unit checks

Fresh Linux workspace `/var/tmp/drone-phase2a-w1w4qy6u` compiled `px4_msgs`,
`px4_interface_node`, `safety_monitor`, and `state_machine_manager` in about
4 min 26 s. All **272 installed schemas** verify against exact PX4 source commit
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`.
[Build](evidence/campaign2/build.log), [schema check](evidence/campaign5/schema-verify.log),
[schema manifest](evidence/campaign5/schema.json),
[source hashes](evidence/campaign5/source-hashes.json).

No make clock-skew warnings appeared in this clean build. It reported an
inherited message-generation warning and an unused compatibility CMake argument
in a package that does not consume it; the interface's compiled profile marker
and installed schemas passed independent verification. The final run reuses
this build only after matching staged/current application source hashes, then
reruns tests in the changed Python runtime.

Simulation QA: **26 tests passed, zero skips** in the final WSL campaign;
earlier completed campaigns each passed the then-current 23 checks.
[Final log](evidence/campaign5/simulation-unit.log). The final set includes three
clock-monitor regressions and three evidence-qualification regressions.
Windows also passed 25 with the existing PX4-source
model test skipped; Windows is not the ROS/SITL qualification platform.

Runtime wheels: pymavlink 2.4.50, fastcrc 0.5.0, lxml 4.8.0, installed only in
the workspace virtual environment. ROS is sourced before import validation.
The final Agent is the existing v2.4.2 build at
`/var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent`, SHA256
`40168f047e431242c316f9f85a2beef82faef97afaa990c63ccc355fe10e0e46`.
[Runtime import check](evidence/campaign5/python-runtime.log),
[dependency install](evidence/campaign5/python-dependencies.log),
[platform inventory](evidence/runtime-inventory.log).
The inventory captured the old default home Agent checkout (v2.4.3); the final
selected path/hash in validation.json identifies the Agent actually used.

## Five pinned SITL cases

All five final trials return **exit 1, ABORTED, disarmed and landed**, with fresh
terminal status/land sources and fresh mission telemetry. No trial arms or
releases the vehicle. Model, release physics, controller/throw parameters and
firmware pin are unchanged.

| Case | Observed result | Intended stimulus coverage |
|---|---|---|
| valid | Preflight ACK ACCEPTED, later source status says checks failed; disarmed abort | PREFLIGHT reached; stabilization not exercised |
| unfavorable_orientation | Same preflight failure | No throw; unfavorable orientation not exercised |
| below_threshold | Same preflight failure | No throw; threshold behavior not exercised |
| launch_timeout | Same preflight failure | Never reaches armed-waiting timeout |
| operator_abort | Same preflight failure | Never reaches armed operator-abort path |

[SITL summary](evidence/campaign5/sitl.json),
[suite output](evidence/campaign5/sitl-suite.log),
[component qualification](evidence/campaign5/validation.json).

The command-result evidence is explicit: RUN_PREFLIGHT_CHECKS kind=3,
result=PREFLIGHT_FAILED (7), accepted=true, ACK=0, status_fresh=true. Native
ULogs independently record command 401/result 0 and the subsequent false
preflight flag while nav_state remains LOITER. Thus these are delivered,
accepted requests with an unsuccessful preflight outcome, rather than missing
ACKs inferred to mean success. [ULog analysis](evidence/preflight-ulog-analysis.json).

At the final check time, decoded PX4 events report missing offboard signal and
mission. Those are mode-specific; they do not prove why LOITER's canArm/status
flag became false. The precise native check/reporting reason remains open.
No parameters or preflight guards were changed to force launch.

The final command returns nonzero because flight safety/behavior acceptance
fails even though `environment_validated`, `ros_environment_validated`, timing,
target assertions and terminal-source freshness are true. That separation is
intentional. It does not close the historical armed-FAULT orientation hazard.

## Earlier setup failures retained

| Attempt | Outcome | Correction / evidence |
|---|---|---|
| campaign1 | Stopped during staging inherited generated build trees; no ROS/SITL started | Stage Git-visible inputs only; [session](evidence/campaign1-session.log), [report](evidence/campaign1/validation.json) |
| campaign2 live suite | Five dependency startup failures, no metrics/release | pymavlink was only in hidden user site; isolate/pin runtime; [suite](evidence/campaign2/sitl.json) |
| campaign3 | Import preflight failed before ROS/SITL | Source ROS before checking rclpy; [import failure](evidence/campaign3/python-runtime.log), [report](evidence/campaign3/validation.json) |
| campaign4 | Qualified timing/ROS environment; five preflight-aborted SITL cases | First complete isolated-runtime result |
| campaign5 | Repeated 138-check ROS pass, 26 QA checks, current target markers and full clock coverage; five preflight aborts | Final measured result, not a flight pass |

No failed attempt was discarded. Phase 1's fresh archive was also verified:
**86 of 86 recorded files match their recorded hashes and sizes**.
[Integrity evidence](evidence/phase1-evidence-integrity.json).

## Evidence and remaining gates

[Raw evidence archive](evidence/raw-evidence.tar.gz) retains complete clock sample
arrays, original suite JSON, per-trial metrics, child logs, generated parameter
environments/model reports and PX4 ULogs. The compact checked-in JSON files
omit large arrays for review. [Archive manifest](evidence/raw-manifest.json)
records archive-relative paths, sizes and SHA256s. Live per-trial directories
remain local and are ignored by Git.

The original WSL time service/parameter state was restored after each lab
session. Reuse the wrapper and requalify; do not infer that the default machine
is now permanently stable or that host UTC is accurate. Native Linux and a
dedicated VM were assessed but not provisioned or benchmarked.

Before Phase 2B airborne recovery work: isolate the native preflight refusal,
then demonstrate nominal end-to-end launch under the same unchanged safety
gates. Preserve operator-only uncertain-command reconciliation, validate source
age separately from receipt age, and investigate the recorded armed-FAULT
orientation hazard without forced disarm or unrealistic model tuning.
