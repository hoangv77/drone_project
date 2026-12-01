# Arming handoff defect — recorded before correction

After the calibration startup correction, campaign1's fresh native trials pass
preflight and complete guarded LOITER and ARM transactions. They abort before
release on “External arming/airborne condition not permitted by current safety”.
Recovery safely disarms while native lockdown and landed state remain confirmed.
This is a second defect exposed after resolving the original preflight blocker.

The new isolated `test_12_arm_reply_precedes_pending_state_handoff` fails against
the unchanged coordinator binary; all eleven preceding throw tests pass.
See `evidence/handoff-before-session.log` and `evidence/handoff-before/handoff.xml`.
It reproduces independent DDS delivery: native armed lockdown and the ARM service
response arrive while the aggregate drone stream still reports command pending
for 250 ms. All sources continue publishing, and the existing 2.5-second handoff
deadline is unchanged.

`ThrowLaunchNode::tick()` confirms native arming when `command_step_ == 3` and
native armed lockdown is fresh, even while `awaiting_command_state_` or
`drone_.command_pending` remains true. The same tick calls `MissionMachine::tick()`
again. `MissionMachine::flight_allowed()` correctly refuses progression while
the command is pending. Its bounded PREFLIGHT waiting branch for FLIGHT-phase
safety requires arming **not yet confirmed**; premature confirmation removes
that waiting case, so the state enters RECOVERY. The mock fixture previously
cleared pending immediately and never exercised this ordering.

Minimum proposed correction: confirm launch arming only after the service
response and matching fresh drone-state handoff have both settled, with no local,
aggregate, or handoff pending flag, in addition to the existing fresh native armed
lockdown requirement. Preserve the core's pending-command guard, permission
checks, freshness limits, uncertain ARM latch, bounded handoff timeout, and safe
ground-only recovery disarm. This narrows confirmation; it does not authorize an
additional command or bypass a safety failure.
