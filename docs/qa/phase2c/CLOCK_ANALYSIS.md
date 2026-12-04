# ACK source-clock analysis

Baseline `c622991`; modern firmware stays pinned to
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`. Physical firmware is untouched.

## Confirmed mechanism

| Clock | Source and role |
|---|---|
| PX4 native/virtual monotonic | `GZBridge::clockCallback()` sets PX4 monotonic time from Gazebo simulated time; uORB status/ACK generation uses native time |
| Agent/ROS wall time | Host system clock; adapter dispatch timestamp and translated DDS source stamps are compared in this nominal domain |
| DDS translated source time | Native timestamp adjusted using XRCE `session->time_offset`, derived from the smoothed native/Agent offset |
| Local monotonic receipt/deadlines | Command/telemetry expiry and bounded retries; independent of wall-time adjustments |

The pinned Micro XRCE client `uxr_nanos()` uses `hrt_absolute_time()` for PX4.
The callback in `uxrce_dds_client.cpp` supplies Timesync's smoothed estimate to
`session->time_offset`; generated DDS serializers apply it to source timestamps.
`Timesync::add_sample()` uses double exponential smoothing, final alpha/beta
0.003. A converged deviation below 100 ms does not reset the filter. Native time
can lag Agent wall time when simulator time progresses differently; host wall/
monotonic qualification does not make those two clocks identical.

The retained adverse trial shows estimated-minus-observed offset rising from
approximately zero at native 29.160 s to 96.370 ms at 30.164 s, then decaying
slowly. Three accepted recovery ACKs reach ROS with source stamps respectively
80.662, 79.948 and 79.348 ms older than their logged requests. Native LAND enters
at 44.488 s. These ACKs necessarily predate actual dispatch and fail its watermark.
This explains the apparent ACK loss without attributing it to PX4 denial or a
host clock step. The exact scheduling/physics event producing the relative
clock shift is not independently isolated; source-domain divergence and filter
lag are established, not a specific CPU or transport fault.

Primary references: [Phase 2B recovery analysis](../phase2b/RECOVERY_FINDINGS.md),
`evidence/clock-replay.json` and `evidence/native-clock-source.json`. The replay
uses the compact retained review, not an unnecessary rerun of Phase 2B. Native
source hashes bind the inspected functions to the unchanged pinned checkout.

## Deterministic regression and correction boundary

`test_43_translated_clock_lag_cannot_confirm_land` delivers ACCEPTED with a
source stamp 80 ms before dispatch and supplies actual active LAND telemetry.
The real unchanged adapter returns ACK_TIMEOUT and keeps the vehicle armed.
All 45 interface checks in the focused baseline run pass, including this
deliberate refusal. A delivered ACK is not a valid confirmation under a bad map.

No permissive ACK correction is made. Accepting receipt time, subtracting 80 ms
from dispatch, clearing watermarks, accepting mode alone, or restarting middleware
around uncertain commands would defeat correlation/replay guarantees. PX4 has no
wire transaction ID to remove the ambiguity. Schema/profile, address/source
checks, authorization, strict dispatch watermark, newer post-ACK status and
timeouts remain unchanged.

The **ACK mapping remains a blocker**. A reviewed protocol/time-mapping correction
needs an explicit uncertainty bound and replay tests, or independently correlated
request identity at the native boundary, before modifying the audited pin or
adapter. Simulated nominal success cannot close that issue.

## Final live repeats and adapter diagnostics

The first final-native-interface nominal attempt expired continuous readiness
before START. A focused repeat reached preflight but returned ACK_TIMEOUT and
safely ABORTED before ARM. An accepted command-401 wire ACK was observed, stamped
7.314 ms after the coordinator's request log. That log precedes actual adapter
dispatch; the exact rejection predicate was not recorded, so this attempt cannot
be classified conclusively as source-old, future-dated or another predicate.

The adapter now logs actual command timestamp/dispatch fence and ignored-ACK
identity, command, accepted flag, source stamp, prior watermark and receipt time.
Validation captures receipt time once for the existing predicate; no tolerance,
identity rule, replay watermark or state-confirmation rule is relaxed. The rebuilt
adapter passes all 45 checks. The subsequent qualified nominal confirms all three
commands and passes flight acceptance, with no ignored ACK in that run. Thus the
logging enables future diagnosis but did not reproduce or fix the live rejection.
See `evidence/final-ACK-timing.json`, `evidence/adapter-trace-live-review.json`
and [the validation chronology](TEST_RESULTS.md).

## Separate source-age correction

The throw coordinator previously renewed attitude/native leases on advancing
timestamps even when the samples were old. Before-fix regressions demonstrate
old and future attitude samples permitting progress. The correction validates
attitude source age (existing 300 ms bound), publisher identity/progression and
native sample age (1.2 s in its native domain) and the existing 1.2 s local
observation lease. The read-only native observer reports query-start wall time
and uORB's native sample age as **separate fields**. Unknown age fails closed.
It never subtracts a native duration from wall time or claims a validated
native-to-wall source-time translation. Repeated/future/old observations cannot
renew the local lease; advancing but native-old samples are independently
rejected. A paused native stream cannot renew progression.

An initial prototype did subtract the reported native duration from query wall
time. Review identified that unproven clock-rate assumption; the final interface
removes it. Earlier prototype trials remain labeled as intermediate evidence.
Final validation rebuilds the affected package and exercises both independent
domains. Physical wall-clock age across a bad native mapping remains part of the
documented clock-mapping blocker, not a fabricated freshness guarantee.

After native unlock, expired attitude now triggers bounded RECOVERY rather than
waiting for the 15-second stabilization deadline. It never confirms a command,
clears an uncertain ARM or force-disarms. These changes close source-age gaps;
they do not make bad ACK timestamps acceptable.
