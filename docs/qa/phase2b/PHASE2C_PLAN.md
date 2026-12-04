# Proposed Phase 2C work and deterministic matrix

These are proposed experiments and acceptance requirements, not flight-ready
behavior or claims that the unexecuted rows already pass. Keep modern SITL and
physical PX4 1.14.3 separate; legacy remains telemetry-only.

## Recovery work

1. Define a supported release envelope before changing stabilization or recovery
   policy. Native throw detection uses speed then descent, without an orientation,
   available-height, angular-rate, or wing-latch veto in that detector. A 15-second
   STABILIZE deadline cannot prevent an impact occurring in under a second.
2. Add read-only contact impulses and rotor/joint velocities to diagnostic worlds.
   ULog actuator outputs establish command demand, not measured rotor thrust.
   The existing z < 0.05 m proxy can miss pedestal/obstacle contact and cannot
   distinguish a safe touchdown from an impact.
3. Audit the release fixture's instantaneous 0.05 m translation and orientation
   change separately from its finite 0.2-second hand force. For orientation
   experiments, establish the intended held attitude before EKF alignment or
   model a physically observable angular push. Do not tune inertia, motor thrust,
   height, or gates merely to make an inverted case pass.
4. Design earlier, bounded recovery based on supported conditions and actual PX4
   mode/actuator response. Demonstrate LAND entry and dynamically achievable
   descent separately from ACK acceptance. Keep serial bounded retries and the
   existing authorization/freshness checks. Never force-disarm airborne/unlocked
   vehicles.
   Campaign2 also delivers accepted LAND ACKs whose translated source stamps
   precede the logged requests by about 80 ms. Native LAND entry occurs, but the
   existing dispatch watermark correctly refuses confirmation. Reproduce and
   diagnose XRCE/native/simulator timestamp mapping before proposing a correction;
   retain replay protection, address checks and post-ACK state requirements.
5. Investigate permanently lost service replies with explicit transaction/state
   reconciliation. Do not clear uncertain ARM or retry it automatically. Existing
   delayed-reply tests cover a reply that eventually arrives, not permanent loss.
6. Add source-age validation for advancing old native/attitude reports. Current
   coordinator callbacks reject nonadvancing stamps but renew receipt leases for
   advancing old samples. The expired-attitude test covers stopped publication;
   it does not establish protection against that separate case.
7. Obtain measured inertia, propulsion, battery and folded/deployed geometry.
   Mechanical wings are manually deployed and latched before launch; there is no
   software actuator or verified latch sensor. Define an operator readiness
   process and a fail-closed response to unknown readiness before physical work.

## Matrix

Use the same pinned firmware, fixed seed where supported, fresh runtime per
trial, exact model hashes, clock qualification, source-freshness evidence, raw
ACK/status/native transitions, complete ground truth and ULogs. Change one
factor at a time. Record every pre-release refusal; do not force arming.

| Group | Deterministic inputs | Required interpretation |
|---|---|---|
| Existing nominal | height 1.2 m; ENU velocity [0.4,0,6.5] m/s; RPY [0.08,-0.05,0] | Full lockdown/release/detection/unlock/stable airborne LOITER and terminal evidence |
| Existing adverse orientation | same height/velocity; roll 2.8 rad | Record failure/recovery, estimator-versus-truth attitude, output demand and contact; no presumed success |
| Existing below threshold | height 0.6 m; velocity [0,0,2] | No fabricated native detection; armed terminal failure cannot pass |
| Existing no-release cases | nominal fixture; launch timeout or explicit operator abort | Confirm native lockdown, no release, safe guarded disarm, disarmed/landed terminal state |
| Upward threshold boundary, proposed | heights 0.6/1.2/2.0 m; vertical speed 4.9/5.0/5.1/6.5 m/s | Map detector's strict threshold and supported envelope; unsupported releases must be explicit failures |
| Sideways/downward, proposed | [6.5,0,0], [0,6.5,0], [0,0,-6.5] m/s at each declared height | No assumption that speed detection implies recoverable flight |
| Orientation/rate, proposed | held roll/pitch 0/0.3/1.2/2.8 rad; independently specified angular push | Native preflight may refuse; preserve refusal; distinguish pose teleport from physical rotation |
| Telemetry loss | isolated ROS publisher stop after verified ARMED_WAITING/STABILIZE | RECOVERY with no false stabilization or forced airborne disarm |
| LAND rejection | isolated adapter DENIED plus coordinator's three rejected LAND attempts | Rejection preserved; bounded attempts; armed FAULT is a failed flight |
| LAND response timing | delayed ACK 150 ms; mode delayed another 150 ms; missing ACK; accepted/no active mode; prior ACK after timeout | No ACK-only success, no automatic adapter retry, fresh active mode and new transaction evidence required |
| Stale reports | stopped attitude publication; proposed advancing-old attitude/native and reordered/future samples | Existing expiry assertions must execute; separately expose and correct source-age gaps |
| Wing readiness, proposed | manual deployed/latched, unknown, unlatched | Record assumption explicitly; unsupported/unknown readiness must prevent launch before any physical authorization |

Only the existing five SITL inputs and the documented isolated ROS fault cases
are part of this phase's executed campaign. The proposed sweeps require a
reviewed fixture and supported-envelope definition first.
