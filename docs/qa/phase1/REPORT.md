# Phase 1 — Throw-launch safety investigation and QA hardening

Baseline: freshly fetched `origin/main` at `a3a0ca8d5c89db4a47b08f0bfc1ab1adf0173945`.
Branch: `codex/phase1-throw-safety`. No merge or push is performed. This report
describes simulation investigation, not approval for physical throw launch.

## Findings and confidence

**Verified:** the preserved November 2 audit contains three unsafe terminal armed
FAULTs that the old runner/suite reported with exit zero. Two orientation trials
reach a Gazebo body-origin height below 0.05 m **0.692 simulated seconds after
release**, then remain armed through recovery timeout. Replay with current
verdicts fails all three. Original metrics, ROS logs, PX4 console logs, SHA256s,
and extracted transitions are preserved in
[historical replay](evidence/historical_replay.json) and
[raw archive](evidence/historical_raw.tar.gz). Missing historical freshness and
ACK fields remain unknown, rather than being reconstructed as successful.

**Verified in pinned native source:** SITL uses modern PX4 commit
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`, not physical firmware 1.14.3.
`MulticopterThrowLaunch::update()` tests translational speed magnitude above
`COM_THROW_SPEED` (5 m/s here), then NED `vz > 0` (falling). It does not test tilt,
angular rate, available height, or wing readiness in that path. The ROS tilt
limit is a post-release stabilization predicate, not a release veto.
That method also caches local-position velocity without explicit source-age or
velocity-validity checks inside the detector itself; this does not imply that
all other Commander health checks are absent.

**Verified timing mismatch:** the coordinator permits 15 seconds in STABILIZE,
whereas the orientation trials reach the near-ground proxy in under a second.
Their ROS transitions show STABILIZE timeout, RECOVERY, three confirmed recovery
commands approximately one second apart, and FAULT after the 30-second recovery
deadline. Starting recovery at this point cannot prevent an earlier impact.
Simulated flight time and ROS wall/steady time are different clocks; the 0.692 s
calculation uses Gazebo timestamps only, not subtraction across clock domains.

**LAND classification:** in both orientation trials, and in the below-threshold
armed FAULT, the adapter logs accepted commands with fresh state confirmation;
the coordinator logs `Recovery command confirmed=true` three times. Its source
selects LAND when not disarming a landed vehicle with native lockdown. Thus the
historical evidence supports **late, accepted mode changes without successful
recovery**, rather than rejection or missing delivery as the explanation for
these trials. These old logs do not contain raw transaction-correlated ACKs or
motor authority evidence. They cannot prove exact wire latency, actual thrust,
or that LAND was dynamically achievable. Historical ACK correlation was weaker
than current main; do not overstate these confirmations.

The below-threshold audit trial has no observed native release, finishes armed
and landed, and has minimum body-origin height about 0.599 m, not world-ground
contact. A pedestal/contact or land-detector/native-lockdown discrepancy is a
**hypothesis**, not a proven cause. Its accepted LAND transitions do not establish
disarm. Keep this finding separate from the two world-ground orientation cases.

**Unresolved physical causes:** provisional inertia, thrust, motor spool-up,
contact geometry, estimator divergence and control authority may contribute.
The orientation trials' estimator altitude loss (~28 m) greatly exceeds the
pose-based loss (~1.84 m), so estimator altitude alone is unreliable evidence.
No isolated experiment here establishes the individual contribution of each
model parameter. Do not tune them just to pass an inverted low-height release.

## Complete control and state path

1. Operator manually deploys and latches the spring-loaded wings before launch.
   No software actuator, readiness sensor or wing-latch interlock exists in this
   stack. The simulator assumes deployed propulsion geometry from the outset.
2. `ThrowLaunchNode` runs only through the opt-in SITL launch. STANDBY requires
   explicit `/drone/mission/start`, fresh disarmed native lockdown, no kill or
   termination, service availability, and the mission core's launch permissions.
3. PREFLIGHT issues guarded RUN_PREFLIGHT_CHECKS → LOITER → ARM, serially, with
   service confirmation and a state-stream handoff. ARM does not bypass checks.
   A confirmed armed/landed lockdown advances to ARMED_WAITING.
4. The Gazebo `ThrowRelease::PreUpdate()` rotates the model, clears the pedestal
   by 0.05 m, and applies a finite 0.2-second hand force. It publishes the release
   event at the end of the push. It does not reset velocity repeatedly.
5. Native PX4 progresses IDLE → ARMED → UNSAFE on speed magnitude → FLYING on
   downward velocity. Disarm returns it to IDLE; disabling throw sets DISABLED.
   `Commander::Run()` updates the detector and assigns actuator lockdown from
   `isThrowLaunchInProgress()`. The native detector owns motor release.
6. The read-only native observer obtains local SITL `actuator_armed` through
   `px4-listener`; it is not a physical MAVLink path. The coordinator requires an
   observed armed lockdown → unlocked transition plus airborne land telemetry.
   Feedback advances ARMED_WAITING → THROW_LAUNCH → STABILIZE.
7. Stabilization requires current valid position/velocity, armed airborne LOITER,
   speed <0.7 m/s and tilt <0.17 rad continuously for one second. It advances to
   STANDBY with RESULT_SUCCEEDED; the armed airborne LOITER hold is the defined
   nominal terminal condition, not a completed landing or disarm.
8. Abort, stage failure, health/source loss or stage timeout stops normal
   progression. Verified safe ground can go directly to ABORTED; otherwise
   RECOVERY awaits external recovery and fresh landed/disarmed evidence.
9. RECOVERY attempts at most three commands, at least one second apart, only
   with fresh status and land telemetry and no in-flight command. DISARM is
   selected only for a landed vehicle with fresh native armed lockdown;
   otherwise LAND is requested. Independent adapter authorization can still
   deny that request. Thirty seconds without verified safe ground gives FAULT.
   FAULT does not force disarm. Reset requires operator action and safe ground.

Native source references inspected locally: PX4
`src/modules/commander/MulticopterThrowLaunch/MulticopterThrowLaunch.{cpp,hpp}`
and `src/modules/commander/Commander.cpp` at the pinned revision. No PX4 source,
physical firmware, or physical parameter store was changed.

## Files and functions implicated

| Finding | Source / functions | Disposition |
|---|---|---|
| Native release has no orientation/height/wing veto | Pinned PX4 `MulticopterThrowLaunch::update`, `Commander::Run` | Investigated; firmware unchanged |
| Tilt is post-release; recovery deadline exceeds impact time | [throw_launch_node.cpp](../../../drone_project/state_machine_manager/src/throw_launch_node.cpp): constructor, `tick`, `issue`; [mission_machine.cpp](../../../drone_project/state_machine_manager/src/mission_machine.cpp): `tick`, `timeout`, `stop_normal`, `ground_confirmed` | Policy unchanged; added command diagnostics and regressions |
| LAND mode does not prove recovery/disarm | Same `tick`/`issue`; [px4_interface_node.cpp](../../../drone_project/px4_interface_node/src/px4_interface_node.cpp): `authorized`, `request_command`, `command_ack_callback`, `check_command` | Recorded separately from terminal safety |
| Missing service response can latch command pending | `ThrowLaunchNode::issue`, `tick`, drone callback | Unresolved recovery blocker; no unsafe automatic clearing |
| Native/attitude advancing but old stamps can appear recently received | Coordinator native/attitude callbacks, `native_fresh`; [native_observer.py](../../../drone_project/simulation/tools/native_observer.py): `main` | Documented; no physical freshness-policy changes |
| Old exit-zero unsafe verdicts | [run_scenario.py](../../../drone_project/simulation/tools/run_scenario.py): `main`; [verdict.py](../../../drone_project/simulation/tools/verdict.py): `evaluate`, `suite_record` | Existing main fixes retained and extended |
| Contact evidence lost after truth loss; gaps can hide contact | Runner `truth`, final report; [evidence.py](../../../drone_project/simulation/tools/evidence.py): `ground_evidence` | Fixed and unit tested |
| Receipt-only terminal freshness; latched earlier success | Runner `record`, final observation window; `SourceProgress` | Fixed for QA evidence; current terminal mission rechecked |
| Logs discarded for successful/unsafe completed processes | [run_suite.py](../../../drone_project/simulation/tools/run_suite.py): `main`; [run_stack.py](../../../drone_project/simulation/tools/run_stack.py): `main` | Persistent per-trial directories, stdout/stderr, bounded test lifetime |
| Windows CRLF prevents Bash startup | `.gitattributes`, `simulation/tools/run_sitl.sh` | LF checkout rule and local normalization; failed attempts retained |

## QA changes implemented

Main already separated execution, behavior, and safety acceptance. This branch
requires additional positive evidence: fresh advancing terminal mission and
drone stamps, no pending command or active failsafe/critical failure, continuous
recent Gazebo truth, and completed guarded command results. Missing fields fail
closed, so old compact nominal reports do not automatically pass the new schema.
Exit zero never overrides metrics, scenario identity or safety failure.

The coordinator now logs each requested command and its adapter response ID,
command/result, success, accepted flag, ACK result, freshness, armed flag and
mode. `command_log_evidence()` requires a completion for every request and
rejects missing/duplicate/mismatched results, NO_ACK, timeouts, rejection, stale
status and wrong terminal command state. This relies on the guarded adapter's
ACK-plus-state contract; it is not cryptographic or wire transaction proof.
Raw versioned ACK and VehicleStatus samples are also retained for investigation.
The runner reads the **current trial's** coordinator log supplied by `run_stack`;
direct `run_scenario` users must supply `--command-log` or acceptance fails.
It does not subscribe to the command input: that would violate the adapter's
existing exactly-one-command-consumer restriction.

Ground contact is explicitly reported with first contact simulator time and
release-to-contact time. An observed contact remains a failure even if truth
subsequently stops. To claim absence of contact requires finite, advancing pose
samples covering release through terminal observation, with no gap >0.5 s in
simulation or receipt time and a last receipt <0.5 s old. Pre-release startup
gaps do not invalidate later airborne coverage. **The z <0.05 m test is a
conservative body-origin proxy, not collision impulse measurement.** It can
miss pedestal/obstacle contacts, and currently rejects even a controlled
post-release world-ground touchdown. A future landing test needs contact and
descent-rate evidence plus an explicitly authorized landing phase; do not
silently reinterpret this proxy as proof of a safe landing.

Each suite keeps metrics, all child logs and runtime under its evidence
directory, even when dependencies fail before metrics exist. The stack bounds
the test to 210 wall seconds and terminates only its tracked child process
groups on teardown. No vehicle disarm is added by test cleanup; ending a SITL
process is not a flight-safety outcome.

## Recovery review and proposed changes

Current relevant deadlines: mission drone/safety/feedback leases 500 ms; native
receipt lease 1.2 s; attitude receipt lease 300 ms; arming handoff 2.5 s;
ARMED_WAITING and STABILIZE each 15 s; THROW_LAUNCH 5 s; RECOVERY 30 s.
Adapter defaults: terminal ACK 2 s and post-ACK state transition 5 s. Normalized
VehicleStatus and land source freshness are each 2 s; position is 500 ms.
Thus a recently published DroneState is not evidence that every underlying
sensor is 500 ms old or less. Per-source flags remain essential.

The adapter requires one writer per critical telemetry source, progressing
timestamps, nonfuture source age, current mission and safety authority, and
exactly one command consumer. ACKs must match command/target, advance the
pre-dispatch/status/previous-ACK barrier, and be followed by newer source status.
IN_PROGRESS does not extend the ACK deadline; rejected terminal ACKs fail;
accepted-but-no-transition gives TRANSITION_TIMEOUT. A wall/steady discrepancy
over 50 ms aborts command confirmation. Wire ACKs have no application request ID:
a newly generated ACK for an old operation can remain ambiguous.

The coordinator's 9-second service deadline reports uncertain outcome without
retrying ARM, but leaves `pending_` true until a response arrives. RECOVERY also
cannot dispatch while `awaiting_command_state_` remains set. A lost recovery
service response has no independent retry deadline once `active_` is false.
The core can eventually FAULT while armed. Exhausting three LAND attempts does
not confirm recovery, and fresh `landed=true` after native unlock is deliberately
insufficient authority for coordinator DISARM. Preserve these restrictions.

Proposals requiring separate review, not implemented as flight policy:

* **Simulation first:** add collision/obstacle contact, motor-command and actual
  rotor-speed evidence; report energy/descent rate and controlled touchdown
  separately. Measure detection, unlock, first thrust, recovery request, ACK,
  mode entry and contact in their own timestamp domains.
* **Simulation first:** identify a launch envelope from measured dynamics and
  available height/angular rate, then test earlier failure escalation against
  that envelope. Do not merely shorten timeouts or relax tilt to pass cases.
* **Simulation first:** correlate recovery request lifecycle explicitly and
  inject ACK loss, service loss and delayed responses. Preserve uncertain ARM
  state, bounded attempts and operator-only reconciliation until proof supports
  any different retry policy. Do not auto-clear a pending ARM.
* **Before flight:** establish PX4/Agent clock synchronization and maximum source
  ages, freshness/provenance for native/attitude samples, and restart behavior.
  Advancing old native or attitude timestamps currently renew receipt leases;
  timestamp progression alone is not source-age proof.
* **Before flight:** define a human-verifiable deployed-and-latched wing
  readiness procedure and a validated interlock if software launch authorization
  is ever proposed. A readiness sensor is distinct from an actuator. The manual
  spring mechanism is not controlled by this software and must not be assumed
  to deploy during recovery.

None of these proposals enables physical commands, modifies PX4 1.14.3, bypasses
checks, or permits forced airborne disarm. `legacy_1_14_passive` remains compiled
telemetry-only, including when callers request `read_only=false` and
`sitl_commands=true`.

## Expanded scenario matrix

[scenario_matrix.json](scenario_matrix.json) defines 43 exact cases, three
repetitions each, for a proposed 129-trial campaign. It is a **test design**,
not a claim of implemented or executed fault injection. Only entries explicitly
mapped to an existing runner are available now. The proposed seed 42 must be
plumbed into and verified across simulator/sensor random sources before claiming
repeatability. Record actual firmware/message/model hashes and simulation
versions, seeds, fixed release state/event, source clock offsets and full logs.
Use isolated fresh worlds, localhost DDS domains and Gazebo partitions.

| Axis | Exact design examples | Required interpretation |
|---|---|---|
| Orientation | Roll 30°, 60°, 90°, 160°, 180°; pitch ±90°; yaw 180° | Characterization until an envelope is validated; never accept contact/armed FAULT |
| Velocity / direction | Up 2, 4.9, 5, 5.1, 6.5 m/s; x/y sideways 6.5; down −6.5; diagonal up/down | Native threshold uses total speed, not just vertical speed; verify actual release velocity from truth |
| Height | 0.3, 0.6, 1.2, 2, 3 m | Unsupported low-height releases fail clearly; do not increase height just to hide a failure |
| Source loss | Status, land, native observation; fresh receipt with frozen/old/future source stamps | Stop progression; missing evidence cannot pass; no forced disarm |
| Commands | LAND DENIED, missing ACK, ACK after deadline, ACCEPTED without LAND state, missing service response | Classify rejection/delivery uncertainty/state timeout separately; require safe terminal evidence |
| Ground truth | 0.6 s gap; loss immediately after contact | Unknown coverage fails; observed contact remains latched |
| Wings | Manually deployed and latched; folded, partial, unlatched, unknown | Only deployed-and-latched is the model assumption; other states must reject before arming/release once a readiness gate exists |
| Operator / deadline | No release; abort before release | Fresh landed/disarmed terminal condition; no native release |

Fault injection must use isolated mock ROS contracts or an explicit SITL-only
bridge. Several rows cannot currently be executed by `run_suite`. Do not turn a
deliberately unsupported release into a successful launch just because a
negative test observed the expected crash. Report test stimulus coverage and
flight-safety acceptance separately.

## Automated tests and fresh SITL

The current modern packages built successfully. All 20 simulation unit tests,
60 deterministic C++ core checks, and three checks against the existing passive
binary passed. The full ROS integration runs failed, including the new recovery
regressions at their arming prerequisites; they are not reported as validated.
All five fresh SITL cases failed before release. A read-only 60-second clock
probe recorded 24 wall/steady steps over 50 ms, maximum 6.47 s, confirming a
timing-contract violation in this WSL environment. It does not prove that every
individual assertion or every preflight denial has the same cause.

See [TEST_RESULTS.md](TEST_RESULTS.md) for executed outcomes, limitations,
reproduction commands and retained evidence. Fresh startup/rejection failures
do not exercise unfavorable-orientation recovery. Historical replay is not a
new flight test.

## Remaining flight-readiness blockers

1. Historical inverted/recovery trajectories impact and end armed FAULT;
   successful LAND mode entry did not establish safe recovery.
2. No validated attitude/rate/height/velocity envelope or release veto; source
   freshness and uncertain service/ACK reconciliation remain incomplete.
3. Clock discontinuities/future timestamps in WSL and test startup behavior
   prevent treating this environment as a proven timing reference.
4. No measured deployed geometry, CG/inertia, thrust/spool-up, battery or sensor
   calibration sufficient to validate this provisional flight model.
5. No wing deployed/latch feedback or software readiness gate; predeployment
   remains an operator assumption, and the spring mechanism is manual.
6. The expanded seed-controlled fault campaign and physical hardware validation
   have not been performed. Physical throw launch remains prohibited.

## Changed-file summary

* `simulation/tools/{evidence,verdict,run_scenario,run_suite,run_stack}.py`:
  stronger evidence, explicit failure reasons, retained logs and bounded runs.
* `simulation/tools/{replay_history,probe_clock}.py`: historical evidence replay
  and a read-only clock diagnostic.
* `state_machine_manager/src/throw_launch_node.cpp`: diagnostics only; no control
  policy or guard changes.
* `simulation/test/{test_evidence,test_verdict,test_suite}.py` and
  `state_machine_manager/test/test_throw_node.py`: QA and recovery regressions.
* `.gitattributes`: simulator Bash LF checkout rule.
* `docs/qa/phase1/`: report, matrix, test results and retained evidence.

The physical adapter, compatibility restrictions, safety monitor, mission core,
flight dynamics and release thresholds are unchanged.
