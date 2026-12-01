# Phase 2A — Stable-clock ROS and PX4 SITL investigation

Base: freshly fetched `main`, `65fe14dcc1f8b346fff364e12b36a168b3e1edc3`.
Development branch: `codex/phase2a-stable-sitl`. Changes remain isolated for
review; no merge or push is performed. Physical firmware, the passive legacy
profile, command authorization, ACK correlation and flight-safety thresholds
are unchanged.

**Result:** the recorded final lab session qualifies for the measured clock,
ROS integration/target coverage, and fresh PX4 terminal-source gates. It does
**not** pass flight acceptance. All 138 ROS checks and 26 simulation unit checks
passed; all five live SITL cases aborted disarmed before release because PX4
accepted the prearm-check command but then reported failed preflight checks.
This is a reliable observation of a remaining launch blocker, not validation
of airborne recovery. Original WSL defaults are restored after the session.

## Clock root cause

Phase 1's 24 large steps were twelve pairs, approximately +6.4 s then −6.4 s,
repeated about every five seconds. A new unchanged baseline reproduced 24
steps above 50 ms in 60 seconds, maximum 6.4236 s. This is not merely slow
Gazebo execution or a test timeout.

The machine runs Windows 11 build 26200, WSL 3.0.5, Ubuntu 22.04, and kernel
6.18.58.1. The kernel enables `hv_utils.timesync_implicit=1`; the guest also
runs `systemd-timesyncd`, synchronized against Ubuntu NTP servers. Windows
reports its clock unsynchronized, sourced from the local CMOS clock
([captured status](evidence/windows-time-status-elevated.log)). NTP
records show guest/host time disagreement of several seconds. Competing host
and guest clock authorities repeatedly move guest CLOCK_REALTIME in opposite
directions while CLOCK_MONOTONIC continues advancing.

This mechanism is consistent with Canonical's explanation of conflicting WSL
host time synchronization and guest NTP. Canonical recommends disabling the
guest client when using host time on Ubuntu 24.04 and earlier. Its documentation
also warns that disabling implicit Hyper-V synchronization does not completely
disable host synchronization. [Ubuntu time synchronization documentation](https://ubuntu.com/wsl/docs/stable/explanation/time-sync/).

Controlled experiments, without changing the clocksource or safety limits:

| Configuration | Observation | Disposition |
|---|---|---|
| Original host implicit sync + guest NTP | 24 steps >50 ms / 60 s; maximum 6.4236 s | Rejected |
| `timesync_implicit=N`, guest NTP retained | Two large steps / 60 s; maximum 6.5021 s | Rejected; residual forceful host updates remain |
| Host authority, guest NTP temporarily stopped | Zero steps >50 ms / 60 s; maximum step 15.742 µs | Idle timing check passed; workload qualification is separate |

Raw probes are in [evidence](evidence/). The selected clocksource stayed `tsc`
throughout. Linux's Hyper-V documentation explains that TSC can be the preferred
clocksource on hosts with frequency scaling; seeing `tsc` alone does not prove
an unstable clocksource. No clocksource change was needed for the measured
improvement. [Linux Hyper-V clock documentation](https://kernel.org/doc/html/v6.19/virt/hyperv/clocks.html).

## Classification of the 38 reported integration failures

[The complete inventory](evidence/phase1-failure-inventory.json) accounts for
all 38 Phase 1 reported failures. They are not 38 independent application bugs:

* 30 serialized child failure elements across 26 distinct test methods;
  four mission methods include both test-body and teardown failures.
* Four extra failure counts in safety pipeline xUnit metadata: its header says
  eight failures but the XML contains four failure elements.
* Four CTest wrapper failures repeating child-suite failure status.

The unchanged Phase 1 binaries and fixtures were rerun under controlled clock
configurations. With implicit sync disabled but guest NTP retained, the report
dropped to two failures (one safety assertion and its wrapper), but that clock
configuration still failed the probe and is not qualified.

With host-only time, the adapter, safety pipeline, mission-node and deterministic
core checks all passed. Five Throw tests then failed in `setUp`, plus one
wrapper. This exposed a separate fixture defect rather than a reason to loosen
telemetry or pending-command guards.

### Fixture handoff defect

`test_throw_node.py::setUp()` replaced the previous mock aircraft with disarmed
LOITER while the previous native-observer-loss test's LAND service response was
still completing. The coordinator correctly waited for armed LAND telemetry
matching that response. The replacement mock never published that state, so
`awaiting_command_state_` stayed set, RECOVERY could not verify safe ground, and
later tests failed before their own targets.

The fixture now restores source publication and lets the old command's response
and matching telemetry settle **before** replacing the mock aircraft. It polls
the existing reset service's pending-handoff refusal, then performs ordinary
safe-ground reset and verifies fresh STANDBY. No coordinator latch is bypassed,
and no production timeout or guard changes. Command responses now carry their
actual request kind, ID and ACK result rather than misleading default fields.

`arm()` checks the PREFLIGHT → LOITER → ARM request sequence and fresh
ARMED_WAITING. State-history assertions use the current test's slice, so prior
test transitions cannot satisfy a later test. Target completion markers are
emitted only after the assertions pass.

The corrected clean run passes every test method associated with the original
serialized failures. [Inventory](evidence/phase1-failure-inventory.json).
The final isolated-runtime run repeats the 138-check pass and all four targeted
completion markers, including the new delayed-response regression.
Markers must come from passed tests in the current CTest TAG, and the clock
monitor must remain alive through workload completion with a recent final sample.
Dedicated regressions reject historical markers and incomplete clock coverage.

### Uncertain-response coverage

A separate coordinator instance receives fresh isolated telemetry while an ARM
service reply is deliberately delayed after the mock armed state appears.
The regression requires uncertain-outcome RECOVERY, refusal to reset, exactly
one ARM request, no disarm while the reply is pending, no launch progression,
and safe landed/disarmed ABORTED after the late reply is reconciled. The test
does not assert that a permanently lost reply automatically recovers; that
application limitation remains open for Phase 2B.

## Reproducible lab environment

`simulation/tools/wsl_clock_session.sh` temporarily stops guest timesyncd,
enables host implicit samples, allows the host sample to settle, and runs the
workload as an unprivileged user. It refuses an existing PX4 process, another
clock session, an active chrony client, non-WSL use, or a root test workload.
Its exit trap restores the original parameter and service activity. It changes
no Windows time settings, physical firmware or persistent WSL configuration.

The default WSL configuration is **not permanently repaired** by this wrapper.
Qualification applies only inside a measured lab session; sleep/resume, host
clock corrections and unmeasured future runs remain outside that qualification.
Windows' unsynchronized absolute UTC is also not validated by a relative clock
stability check. Do not transfer this setup to physical flight control.

`run_lab_validation.py`:

1. Requires the exact modern PX4 commit and, on WSL, host-only clock authority.
2. Runs a 60-second clock gate before starting tests, then monitors the entire
   build/ROS/SITL workload. Both per-sample steps and cumulative offset changes
   must stay within 50 ms; a sampling gap above 200 ms invalidates measurement.
3. Copies only Git-visible source inputs into a fresh Linux filesystem workspace,
   excluding inherited build/install/runtime trees and host file timestamps.
4. Generates `px4_msgs` from pinned firmware, builds a clean overlay, and verifies
   installed schemas against the firmware manifest before integration tests.
5. Runs ROS tests serially, records xUnit and target-state evidence, then reruns
   all five existing SITL cases with unchanged model/configuration inputs.
6. Separates clock/ROS qualification, PX4 terminal-source freshness, and flight
   acceptance. A crash or armed FAULT can never become a successful launch
   merely because the environment is stable.

Using the Linux filesystem for Linux builds also follows Microsoft's file
storage guidance. It avoids unnecessary cross-filesystem work; it is not the
identified cause of the alternating clock steps. [Microsoft filesystem guidance](https://learn.microsoft.com/en-us/windows/wsl/filesystems).

Runtime dependencies are pinned in `simulation/requirements-lab.txt`, installed
as wheels into a workspace-local virtual environment with ROS/system packages
available. User site packages remain disabled. A dedicated import preflight
sources ROS before checking rclpy, Gazebo and MAVLink dependencies. The final
run uses the retained Agent v2.4.2 binary with a recorded SHA256; the default
home source checkout reports v2.4.3 and is not the selected final Agent.

Earlier campaign setup failures are preserved: an interrupted copy of inherited
generated build trees, five startup failures from a hidden user-site pymavlink
dependency, and an import preflight that initially omitted ROS setup. They are
test-harness/environment defects, not aircraft recovery outcomes. The final
run reuses the clean build only after checking its source hashes and installed
firmware schemas, and reruns ROS tests after changing the Python environment.

See [SETUP.md](SETUP.md) for commands and [TEST_RESULTS.md](TEST_RESULTS.md) for
the executed campaign, exact scope of qualification and remaining failures.

## Environment choice

| Candidate | Assessment | Validation status |
|---|---|---|
| Dedicated native Ubuntu 22.04 Linux | Preferred reference platform for later release qualification: fewer host/guest clock authorities and no WSL suspend/time injection. Keep one disciplined time authority and the same gates. This is an engineering recommendation, not a measured comparative reliability claim. | Not provisioned or tested here |
| Dedicated Linux VM | Viable if guest/host time authority, suspend and snapshots are controlled; a VM alone does not remove clock conflicts. | Not provisioned or tested here |
| Corrected WSL lab session | Practical local development/test path, using host authority, a fresh Linux workspace and continuous measurement. | Only the recorded campaign can qualify; see results |
| Original WSL settings | Demonstrably violate the 50 ms timing contract. | Rejected |

## Remaining application defects and proposed Phase 2B

* **First unblock preflight without bypassing it.** In all five final trials,
  native ULog command 401 receives ACCEPTED, but later native VehicleStatus
  changes `pre_flight_checks_pass` from true to false in LOITER. The adapter
  correctly returns PREFLIGHT_FAILED (7), accepted=true, ACK=0, status_fresh=true;
  the coordinator aborts disarmed. This reproduces the Phase 8.5 preflight
  blocker under stable clocks, independently of ROS fixture failures.
  [Native timelines and decoded events](evidence/preflight-ulog-analysis.json).
  The pinned [command handler](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/commander/Commander.cpp#L1666)
  runs a forced health update, and the [status producer](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/commander/Commander.cpp#L2078)
  derives the flag from `canArm(nav_state)`. Decoded events include
  missing offboard signal and mission, which are mode-specific and do not by
  themselves establish the cause of LOITER refusal. The precise check/reporting
  reason is unresolved; add targeted firmware health diagnostics in a separate
  reviewed SITL experiment. Do not ignore a false flag, add offboard/mission
  inputs merely to get a pass, or treat ACCEPTED as successful preflight.
* A permanently lost command-service response can leave the coordinator pending
  and prevent automatic recovery/reset. Preserve uncertain ARM state while
  designing explicit transaction reconciliation; do not auto-clear it or retry
  ARM merely because a timeout elapsed.
* Native/attitude callbacks reject repeated timestamps but do not establish
  absolute source age for advancing old reports. Expired-receipt coverage does
  not validate this separate replay/source-age limitation.
* The historical inverted-release recovery failure remains an application and
  dynamics safety blocker. Native speed/fall detection lacks an orientation or
  height veto; late LAND mode entry does not prove stabilization or safe landing.
* Phase 2B should measure actuator authority, contact/obstacle events, source
  clocks and available recovery time; define a supported launch envelope before
  proposing recovery timing changes. Keep low-height/unsupported releases as
  explicit failures rather than tuning the provisional model to pass them.
* Mechanical wing deployment/latching is manual and remains a predeployment
  assumption. No deployment actuator or software readiness interlock is added.

All physical restrictions remain: PX4 1.14.3 is untouched,
`legacy_1_14_passive` is telemetry-only, and physical flight commands stay disabled.

## Commit and changed files

Branch `codex/phase2a-stable-sitl`; commit intent: stabilize the isolated clock
session, repair fixture handoff, and preserve qualified ROS / blocked SITL evidence.

| Files | Change |
|---|---|
| `simulation/tools/wsl_clock_session.sh` | Reversible host-authority WSL lab session; unprivileged workload |
| `simulation/tools/run_lab_validation.py`, `simulation/requirements-lab.txt` | Clock-gated clean build, isolated runtime, hash-verified reuse, targeted assertions and SITL reports |
| `simulation/tools/probe_clock.py`, `simulation/test/{test_clock,test_lab_gate}.py` | Continuous/cumulative timing checks, current-run evidence and regressions |
| `state_machine_manager/test/test_throw_node.py` | Complete old command handoff before replacing mock state; verify current-test prerequisites/targets |
| `state_machine_manager/test/test_throw_uncertain_response.py`, `state_machine_manager/CMakeLists.txt` | Isolated delayed ARM-response regression |
| `.gitattributes`, `docs/qa/phase2a/` | Preserve raw logs, reports, setup, failure inventory, source/schema hashes and archived evidence |

No flight implementation, safety policy, adapter command guard, physical profile,
native firmware, launch threshold, model parameter or wing mechanism was changed.
