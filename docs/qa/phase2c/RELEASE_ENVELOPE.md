# Simulator release envelope and admission limits

This is a **single-reference-fixture admission rule**, not a physical flight
envelope or a claim that nearby angles/speeds are safe. The mass, inertia,
propulsion and deployed geometry remain provisional. No hardware command
authority is introduced.

## Admitted release plan

`drone_project/simulation/config/release_envelope.json` admits only the existing
measured nominal plan (numerical tolerance 1e-9 is representation tolerance):

| Planned input | Reference |
|---|---|
| Height above world datum | 1.2 m |
| ENU velocity input | [0.4, 0, 6.5] m/s |
| Release RPY input | [0.08, -0.05, 0] rad |
| Specified angular input | [0, 0, 0] rad/s; no imposed angular impulse |
| Orientation fixture | Existing `legacy_pose_step`, explicitly identified |
| Wing readiness | Explicit `deployed_latched` manual attestation |

The height and velocity are generator inputs, not claims that actual release
velocity equals the requested force-integral target. Existing measurements
establish an upward nominal trajectory and stable airborne LOITER; they do not
establish a general recoverable altitude/time margin. The proposed 0.6/2.0 m,
4.9/5.0/5.1 m/s, sideways/downward, held-angle and nonzero-rate cases are **not
admitted for armed flight** until separately qualified. Their pure planned-input
matrix produces refusal decisions, not successful flight results.

No-release timeout/abort controls require the same 1.2 m fixture, upright hold,
zero angular input and explicit wing attestation; no release is permitted by
those cases. Existing PX4 preflight, ten-second continuous readiness, command
authorization and native throw detection remain authoritative.

## Observable pre-release refusals

- The harness refuses missing/nonfinite/malformed plan fields, unsupported
  height/direction/orientation/rate/fixture and unknown/unlatched wings before
  mission start. It records `policy_refusal_verified` separately; the existing
  flight verdict still fails unsupported scenarios.
- The throw node independently requires startup operator wing attestation;
  `manual_wing_state` defaults to `unknown` and is read-only. Bare launch never
  assumes deployment. The test fixture's explicit declaration is a simulated
  manual assumption, not a latch measurement.
- START requires fresh native armed-lockdown observations confirming disarmed
  state, fresh held attitude below the existing 0.17 rad stabilization criterion,
  and the existing fresh safety/command-service checks. Unstable held attitude,
  unknown wings and unlatched wings cause no PX4 request in the ROS regressions.
- Native PX4 still owns arming checks, speed/descent throw detection and motor
  lockdown. No forced disarm, bypassed check or synthetic health telemetry exists.

## Conditions that cannot be verified as physical safety

There is no latch sensor, measured real aircraft release velocity/rate, calibrated
recovery-height limit or verified propulsion/inertia model. A future manual throw
cannot be inferred from a preflight snapshot. The current fixture rotates pose
nearly instantaneously before its finite push, so zero *specified* angular input
does not certify physically plausible rotational motion. Diagnostics expose that
limitation; they are not flight-controller authority.

Operator requirements for any future independently reviewed hardware work are
manual deployment/latch inspection, agreed release conditions, clear recovery
area and independent failsafe approval. None is asserted satisfied by this
simulator configuration. Unknown information cannot count as verified readiness.

Acceptance of this reference fixture requires the full guarded/native sequence,
fresh source/terminal evidence, continuous independent truth/diagnostics, stable
airborne LOITER and no observed prohibited contact. More general support remains
blocked pending the measured envelope and physically observable angular fixture
in [Phase 2D](PHASE2D_PLAN.md).
