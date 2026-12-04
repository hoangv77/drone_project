# Phase 2B recovery investigation

Review date: December 3, 2026 (America/Chicago). This investigation uses modern
SITL only. Raw campaign2 logs, ULogs and independent Gazebo pose traces remain
authoritative; [the review summary](evidence/campaign2-review.json) is reproducible
with `summarize_campaign.py` and `analyze_flight.py`.

## Nominal baseline established before interpreting recovery

Campaign2's `valid` case completes guarded preflight, LOITER and ARM, armed
native lockdown, release, native detection/unlock, THROW_LAUNCH, STABILIZE and
successful STANDBY while armed and airborne in LOITER. Gazebo confirms a 7.473 m
peak and continuous pose coverage without the prohibited ground-height proxy.
Native detection is observed 0.751 s after release and stabilization after
3.939 s in the ROS receipt-time domain. These timings are observations, not a
physical launch envelope. Native ULog logs separately show speed detection at
29.016 s and motor unlock at 29.712 s; do not subtract those native timestamps
from ROS receipt elapsed times or Gazebo event times without alignment.

## Unfavorable orientation remains an unsafe outcome

The unchanged release input is 1.2 m, ENU velocity [0.4, 0, 6.5] m/s, roll 2.8 rad.
Independent Gazebo pose shows a 2.512 m peak, maximum tilt near pi radians, and
first z < 0.05 m at 0.712 simulated seconds after the release event. The model
ends armed, not landed according to PX4, in LAND and mission FAULT. The verdict
correctly fails for contact, armed FAULT, and unverified command completions.

The coordinator reaches STABILIZE at ROS elapsed 39.267 s, RECOVERY at 54.267 s
on its unchanged 15-second stabilization deadline, and FAULT at 84.287 s after
the unchanged 30-second recovery deadline. This is not a LAND refusal preventing
an otherwise timely recovery: the ground-height crossing occurs well before
the stabilization deadline. A quicker recovery policy needs a supported release
envelope and physical feasibility evidence; changing timeouts alone does not
demonstrate that this throw is recoverable.

## Actual LAND entry versus ACK confirmation

The native ULog contains accepted mode-command ACKs at native 44.476, 46.516 and
48.616 s. Native `vehicle_status.nav_state` changes from 4 (LOITER) to 18 (LAND)
at 44.488 s. The ROS wire observer also records all three accepted ACKs addressed
to the adapter's system/component 1/191. The adapter nevertheless returns
ACK_TIMEOUT for each request and preserves the failure.

The wire ACK source stamps are respectively 80.662, 79.948 and 79.348 ms **older
than the coordinator's logged request wall time**. Dispatch occurs after that
log. In `PX4InterfaceNode::command_ack_callback`, the source stamp must exceed
`status_timestamp_at_request`, which includes the actual dispatch timestamp.
These ACKs necessarily fail that predicate. They are delivered ACKs that cannot
meet the existing correlation contract, rather than absent native ACKs or a
confirmed native LAND rejection. The neighboring-log comparison is read-only
diagnostic evidence; PX4 supplies no transaction ID, so it cannot authorize
accepting an ACK or weakening the replay guard.

Campaign2's below-threshold case similarly has delivered accepted LAND and
DISARM ACK stamps 84.812, 88.289 and 87.716 ms older than the logged requests.
It eventually reaches disarmed/landed ABORTED with native lockdown retained,
but its command evidence is incomplete, so the overall trial correctly fails.
It does not produce native throw unlock; sampled actuator outputs remain zero.

Native DDS `timesync_status` confirms a separate mapping error: estimated-minus-
observed offset is approximately zero through native 29.160 s, then 96.370 ms
at 30.164 s and about 92.3 ms at 44.220 s. The pinned XRCE callback uses the smoothed
`Timesync::offset()` as `session->time_offset`, and generated DDS serialization
applies it to outgoing source timestamps. `Timesync` uses final alpha 0.003 and
a 100 ms deviation threshold, so this sub-threshold change decays slowly. That
explains why delivered ACK stamps can predate dispatch despite a healthy host
wall/monotonic clock. The trigger for the native/Agent offset shift after
release is not established; inspect simulator/native clock behavior in Phase 2C.
Keep the
dispatch watermark, ACK address checks, source-newer status, and bounded serial
recovery attempts. A LAND mode label is insufficient evidence of safe descent.

## Motor and attitude evidence has limits

Unfavorable-orientation native output samples span 0 to 1000 and normalized
motor demand reaches 1.0 after unlock. This proves actuator command demand,
not measured rotor speed or thrust. The 0.2-second ULog review samples show at
most 0.311 rad estimated tilt while the independent world pose becomes inverted.
These maxima come from different clocks and are not a synchronized attitude
error measurement.

The release plugin `ThrowRelease::PreUpdate()` instantaneously rotates the
already aligned vehicle and raises it 0.05 m before applying a finite 0.2-second
hand force. That rotation is not an observed physical angular push. A fixture
with a held initial attitude or a physical angular impulse is needed before
generalizing these recovery results to a real vehicle. No model parameters,
propulsion, world datum or release conditions were tuned in this phase.

The z < 0.05 m check is a conservative ground-height proxy. It cannot identify
all pedestal/obstacle contacts, contact impulse, or rotor thrust. Explicit
contact and rotor/joint diagnostics are recommended, not claimed implemented.

## Fault-injection evidence and remaining blockers

The isolated ROS tests cover airborne LAND denial, missing ACK, delayed ACK
followed by delayed LAND mode, accepted ACK with no mode transition, a late ACK
from a prior transaction, stopped attitude publication, bounded rejected LAND
attempts, and an uncertain ARM service reply. `target-coverage.json` records
assertions completed by the current CTest run. A passing mock contract test does
not convert a failed real SITL recovery into a pass.

The stopped-attitude test is an expiry test. Advancing but old attitude/native
samples and permanent service-reply loss are separate known gaps, not covered
by that claim. Native-observer timestamp progression currently renews a receipt
lease, and the coordinator's attitude callback rejects nonadvancing stamps but
does not carry their source age. No uncertain ARM request is cleared or retried.

The fresh completion campaign reproduces the adverse failure: contact at
release +0.696 simulated seconds, native LAND at native 44.312 s, and armed
FAULT. Its three recovery ACK source stamps are 88.653, 79.986 and 79.427 ms
older than their logged requests. Below threshold again reaches disarmed/
landed ABORTED with incomplete command confirmation and zero sampled actuator
outputs. Both no-release cases pass, including the operator abort that could
not reach readiness in the earlier campaign. See `completion-review.json`.

Mechanical wings remain a manually deployed/latched assumption with no software
actuator or verified latch sensor. Physical flight and legacy PX4 1.14.3 commands
remain outside this phase. See [Phase 2C proposals](PHASE2C_PLAN.md).
