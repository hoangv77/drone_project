# Safety constraints for agent work

Apply these before minimizing tests. Efficiency never overrides a required
safety regression or permission boundary. [PROJECT_STATUS](PROJECT_STATUS.md)
distinguishes implementation completion from flight acceptance.

## Separate physical and simulator authority

- NxtPX4 V2 `nxt_dual_px4_1_18_passive` pins official v1.18.0 and constructs
  no command/ACK endpoints even with conflicting parameter overrides. It is a
  software compatibility candidate only. Output 5–8 ordering changes require
  independent hardware verification; see the
  [migration report](../PX4_STABLE_FIRMWARE_MIGRATION.md). CM4 UART mappings,
  physical flashing and target qualification remain separately authorized work.

- Physical PX4 1.14.3 uses build/runtime `legacy_1_14_passive`, firmware-derived
  schemas and telemetry-only behavior. Do not publish physical flight commands,
  automatically arm motors, upgrade firmware or enable throw launch.
- The proposed CORVON replacement has unconfirmed physical identity. Its
  `h743_v2_px4_1_18_passive` profile pins official PX4 v1.18.0 and disables
  command construction even with conflicting overrides. The
  [H743 compatibility report](../../H743_PX4_COMPATIBILITY_REPORT.md) documents
  board/power/peripheral checks still required; it grants no hardware authority.
- Modern `modern_px4` SITL is pinned to
  `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`. Use a dedicated localhost DDS
  domain, matching `px4_msgs`, fresh runtime and no physical controller. Do not
  change the audited firmware pin without a compatibility review.
- Keep compile-time and runtime profiles consistent. Follow
  [CM5 compatibility](../../deployment/cm5/COMPATIBILITY.md); topic renaming is
  not schema translation. Passive deployment is not flight authorization.
- Run one manager/adapter command authority per graph. The passive mission node
  and opt-in SITL throw node are different executables; do not conflate them.

## Preserve command and evidence gates

- Keep native health checks, failsafes, freshness/source identity, monotonic
  expiry, source-age checks and command authorization. Never fabricate telemetry.
- Require matching terminal ACCEPTED ACK **and** source-newer confirming active
  mode/armed state. ACKs have no wire transaction ID; a local ROS request ID does
  not remove replay ambiguity. Preserve dispatch watermarks and address checks.
- Do not automatically clear or retry uncertain ARM, reset through a pending
  transaction, force-arm/disarm, or force-disarm an airborne/unlocked vehicle.
  Preserve bounded serial recovery and grounded/native-lockdown evidence.
- Do not relax gates, tune physics or discard failed trials to obtain a pass.
  Ground impact during required airborne recovery, armed terminal FAULT, stale/
  missing terminal sources or incomplete ACK/state evidence must fail acceptance.
  Process exit zero or a LAND label alone does not establish safe recovery.
- Do not subtract timestamps across ROS receipt, Gazebo and PX4 native domains
  without alignment. Host clock qualification and DDS clock mapping are separate.
- Native observer query wall time and native sample age remain separate checks;
  unknown age fails closed. Do not convert native duration into a wall source
  stamp without a validated clock-rate map.
- Retain original logs/ULogs and hashes. Reuse evidence only for its unchanged,
  matching source/profile/environment; identify historical evidence explicitly.

## Remaining physical assumptions

Wings are manually deployed/latched; there is no software actuator or verified
latch sensor. Phase 2C START defaults to unknown readiness and requires explicit
startup attestation. Its simulator plan admission does not prove a future manual
throw or actual latch state. The model's mass, inertia and propulsion remain provisional.
Vision detection/recording is not a validated tracking/precision-landing system;
`visual_landing_permitted` remains false. Physical throw launch and flight remain
blocked by the [release gates](../qa/phase8_5/RELEASE_GATES.md), regardless of a
successful nominal simulator run. See [Phase 2C proposals](../qa/phase2b/PHASE2C_PLAN.md).
