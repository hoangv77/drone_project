# Recovery behavior and observation limits

## Confirmed previous failure

The unchanged Phase 2B adverse release contacts the ground-height proxy at
release +0.696 simulated seconds and ends in armed FAULT. Native LAND enters,
but only after the 15-second stabilization deadline. Its delivered accepted
ACK stamps fail dispatch correlation. LAND acceptance/mode entry therefore
does not establish either timely prevention or dynamically feasible recovery.
See [retained findings](../phase2b/RECOVERY_FINDINGS.md) and
[clock analysis](CLOCK_ANALYSIS.md); these historical traces are not new tests.

The original fixture rotates pose and translates 0.05 m nearly instantaneously,
then applies a finite 0.2-second hand force. It supplies no physically observed
angular push for that rotation. Native estimated attitude can remain near
upright while world pose is inverted. An earlier attitude-based LAND threshold
would not be justified by that artifact. No arbitrary timeout, mass, inertia,
motor constant or release force is tuned to make it pass.

## Implemented safety improvement

- Unsupported *planned* height/direction/orientation/rate and unknown/unlatched
  wings are refused before mission start; the coordinator independently refuses
  missing wing attestation or unstable held attitude. The earliest reliable
  adverse indication in this fixture is its known unsupported plan, before ARM.
- Old, future and repeated attitude/native samples cannot renew source leases.
  After unlock, attitude expiry enters bounded RECOVERY on the existing 300 ms
  lease, rather than allowing a 15-second stabilization wait with invalid input.
- Recovery still uses authorized, serial bounded LAND/grounded-lockdown DISARM
  requests with valid ACK/newer-state requirements. It never force-disarms an
  airborne/unlocked vehicle or clears/retries uncertain ARM.
- Permanent ARM reply loss remains latched through RECOVERY and FAULT, with no
  new command or RESET through uncertainty. A final mock-server response is used
  only after test assertions for executor teardown, never as recovery evidence.

These changes improve refusal and invalid-input response. They do not prove an
inverted airborne aircraft can recover, or turn the unresolved clock mapping
into a confirmed command result.

## Read-only diagnostics

`ThrowDiagnostics.cpp` requests observation components and publishes body world
velocity/rate, pose/quaternion and four rotor-joint velocities at 50 simulated
Hz. It issues no pose/velocity commands, forces or controls. A contact sensor
and the standard Gazebo Contact system report contact pairs, positions and
backend wrenches. Existing collision shapes, masses, inertia, thrust, motor
constants and `ThrowRelease.cpp` remain unchanged.

The raw contact record leaves solver impulse unknown. `analyze_diagnostics.py`
can integrate reported force magnitudes over observed intervals as a **partial
scalar force-time exposure** in N s. It is not a calibrated solver impulse or
net vector impulse; missing samples/force/frame information cannot be inferred.
Motion coverage and observed post-release contact tighten acceptance; a contact
above the old z < 0.05 m proxy also fails. Unsupported refusal never becomes a
successful flight verdict.

The contact topic must be nested under `<sensor><contact><topic>` in Gazebo
8.15.0. The first campaign used an incorrect topic location and recorded zero
contact messages; it is retained as intermediate evidence, not accepted under
the final contact requirement. The [pinned Contact implementation](https://raw.githubusercontent.com/gazebosim/gz-sim/gz-sim8_8.15.0/src/systems/contact/Contact.cc)
publishes nonempty contacts only. Observed prelaunch support contact establishes
sensor operation, but silence is not a continuous zero-contact heartbeat.
Independent motion/ground-truth coverage remains necessary; complete calibrated
contact history is not established.

`--diagnostic-drop` is a distinct, disarmed-native-lockdown-only experiment for
unsupported inputs. It never calls mission START, ARM or a recovery command.
It records an unsupported/failed flight verdict even when diagnostic collection
is complete. New drop data must not be described as powered recovery success.
The archived powered Phase 2B failure and fresh powered nominal serve different
purposes; they are not interchangeable evidence.

## Measured diagnostic results

| Experiment | Observed result and limit |
|---|---|
| Latest final-source powered nominal | Peak independent height 7.304 m; detection +0.761 s, coordinator stabilization +3.823 s and independent truth stabilization +3.837 s after release; fresh airborne LOITER; motion coverage and prelaunch contact observed, no post-release contact observed |
| Disarmed below-threshold drop | First contact +0.488 simulated s at body height about 0.599 m, exposing contact missed by the old 0.05 m height proxy; never armed, motor output zero |
| Disarmed adverse drop | First contact +1.552 simulated s; peak 3.988 m, world tilt up to 3.092 rad; never armed, motor output zero; failed flight verdict |
| Adverse fixture motion | A 2.8 rad pose change across a 20 ms sample interval has endpoint rate integral about 5.17e-18 rad; source confirms the pose step. Later impact rate reaches 72.93 rad/s; it is not the imposed release angular velocity |
| Attitude and rotor observation | Adverse receipt-aligned estimator tilt reaches only 0.292 rad while world pose inverts; not a synchronized attitude-error estimate. Unpowered joint speeds remain below 2.1e-13 rad/s; latest nominal reaches 93.55 simulated joint rad/s |

Intervals above use their recorded domains; Gazebo contact/release differences
use the same simulated clock. Coordinator/native timing is not substituted for
an independently validated cross-domain event alignment. Native nominal motor
demand reaches 1/output 1000, but that is not measured hardware thrust.

The below/adverse scalar force-time exposures are 9.199/7.653 N s over observed
post-release intervals, **including support forces**. They are partial exposure,
not impact-only, net or solver impulse; completeness remains false. Raw records
and analysis are in `evidence/corrected-diagnostics-review.json`,
`evidence/corrected-native-review.json`, `evidence/final-nominal-diagnostics.json`
and `evidence/final-native-review.json`. Intermediate prototype runs are labeled
in [TEST_RESULTS](TEST_RESULTS.md); only the latest nominal uses the final separate
native-age/query-wall interface and rebuilt diagnostic adapter.

## Remaining safety limits

Actual release rates/heights, wing latching, propulsion/inertia and calibrated
contact impulse are not established for hardware. Gazebo motor-model joint
velocities use its factor-10 slowdown; they are not measured hardware rotor
RPM/thrust. Receipt-aligned attitude plots cannot prove exact native/Gazebo time
alignment. A physically plausible angular fixture and an independently measured
recoverable envelope remain necessary before broadening admission or selecting
a physically feasible recovery action. See [Phase 2D](PHASE2D_PLAN.md).
