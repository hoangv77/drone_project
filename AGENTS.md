# Drone project agent guide

ROS 2 Humble companion software for PX4: telemetry, guarded command handling,
safety permissions, mission coordination, optional vision/recording and CM5
passive deployment. Gazebo throw-launch testing is a separate modern SITL path.

Current user-confirmed companion is **Waveshare CM4 Lite / Nano-B, Ubuntu
22.04.5 ARM64, ROS 2 Humble**. The `deployment/cm5/` name and historical
CM5/LXD instructions remain, but do not establish CM4 UART or boot mappings.
Official NxtPX4 V2 v1.18.0 software selection uses explicit telemetry-only
`nxt_dual_px4_1_18_passive`; legacy vendor 1.14.3 remains the deployment default.
Read the [stable migration report](docs/PX4_STABLE_FIRMWARE_MIGRATION.md) and
[CM4 runbook](docs/CM4_STABLE_DEPLOYMENT.md) before changing that boundary.
This profile does not authorize flashing, physical commands or flight.

## Start with the task

1. Check `git status --short --branch` and recent relevant history. Preserve local
   work; do not merge development branches or push without task authorization.
2. Identify the subsystem using the table below. Read its context section and
   only the linked source/contracts needed for the requested change.
3. Plan substantial work briefly. For an investigation, state a hypothesis and
   the minimum evidence that would confirm or reject it before collecting logs.
4. Choose justified checks with [TESTING_GUIDE](docs/agent/TESTING_GUIDE.md).
   Expand reads/tests only for unresolved dependencies, failures or safety risk.
5. Report the change, checks executed, checks skipped and why, and remaining
   blockers concisely. Update context only for material architecture/status changes.

Do not read every linked document at startup. Use
[PROJECT_STATUS](docs/agent/PROJECT_STATUS.md) for progress/blockers,
[ARCHITECTURE](docs/agent/ARCHITECTURE.md) for component boundaries and
[FILE_MAP](docs/agent/FILE_MAP.md) for source locations and paired edits.

| Task | Start here |
|---|---|
| PX4 telemetry, commands, message compatibility | `drone_project/px4_interface_node/`; FILE_MAP and SAFETY_CONSTRAINTS |
| Safety policy or permissions | `drone_project/safety_monitor/`; SAFETY_CONSTRAINTS and TESTING_GUIDE |
| Passive mission FSM or throw coordinator | `drone_project/state_machine_manager/`; ARCHITECTURE and FILE_MAP |
| Throw physics, readiness, verdicts or regression | `drone_project/simulation/`; PROJECT_STATUS and TESTING_GUIDE |
| Camera, AprilTag input or recording | `drone_project/vision/` (ROS package `drone_vision`); ARCHITECTURE and FILE_MAP |
| CM5 schema, activation, services or passive runtime | `deployment/cm5/`; compatibility guide and TESTING_GUIDE |

## Safety and compatibility

- Physical PX4 **1.14.3** uses `legacy_1_14_passive`: telemetry only. Do not
  enable physical arming, motor commands or physical throw launch.
- Modern SITL uses `modern_px4`, pinned to
  `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`; match generated `px4_msgs` and
  build/runtime profile. Changing topic suffixes does not convert schemas.
- Preserve failsafes, source freshness/identity, authorization, ACK correlation,
  bounded command handling and ground-only disarm. Do not clear uncertain ARM.
- Unsafe recovery, armed FAULT, stale/missing evidence, and ACK-only outcomes
  cannot pass flight acceptance. Keep failed evidence and nonzero safety exits.
- Read [SAFETY_CONSTRAINTS](docs/agent/SAFETY_CONSTRAINTS.md) before changing any
  boundary above. Simulation success is not hardware flight approval.

## Current verified baseline

Phase 2B established nominal launch. Phase 2C adds source-age/wing-readiness
guards, narrow simulator-plan admission and contact/motion diagnostics; acceptance
remains incomplete for clock mapping and a measured recovery envelope. Read
[the Phase 2C report](docs/qa/phase2c/REPORT.md) for version-matched validation and
retained failures. Full flight acceptance fails. Use PROJECT_STATUS and linked
reports instead of repeating resolved investigations; counts are session-specific.

## Keep exploration and execution small

- Prefer targeted filenames, then bounded content reads; reuse unchanged files
  already read in this task. Do not dump whole directories into context.
- `.rgignore` excludes generated/cache trees, logs, binaries and QA evidence from
  routine ripgrep discovery. It changes searches only; it does not delete evidence
  or change Git tracking. Open a specific excluded file explicitly when needed.
- Start with summaries under `docs/qa/phase1/`, `phase2a/`, `phase2b/` or
  `phase8_5/`; open raw logs/archives only for a concrete unresolved question.
- Examples, from repository root:

  ```text
  rg --files drone_project/state_machine_manager
  rg -n -m 12 'pending_|awaiting_command_state_' drone_project/state_machine_manager/src/throw_launch_node.cpp
  ```

- Documentation-only changes: validate paths, links, formatting and search
  behavior; no ROS build or SITL. Small code changes: focused unit checks first.
- ROS contracts: build affected packages and required consumers; add integration
  coverage for cross-package changes. Safety/PX4 changes need relevant regressions
  and qualified simulation when changed behavior or acceptance criteria require it.
- Reuse existing evidence only for unchanged behavior with matching source,
  profile/schema, dependencies and environment. Never call it a new execution.
- Reuse valid builds; do not reinstall dependencies or run expensive campaigns
  by default. Establish the need first. Never skip required safety coverage.
