# Targeted file map

Paths below are relative to repository root. Start with filenames in the relevant
directory, then open the named implementation and test. Keep summary reports
separate from large raw evidence in searches; [AGENTS.md](../../AGENTS.md)
describes the discovery sequence.

| Area | Implementation and contracts | Tests / companion edits |
|---|---|---|
| PX4 adapter | `drone_project/px4_interface_node/src/px4_interface_node.cpp`, `msg/DroneState.msg`, `msg/CommandContext.msg`, `srv/ExecuteCommand.srv`, `srv/SetFlightMode.srv` (paths after the first share that package root) | Same package `test/test_flight_mode.py`, `test/test_legacy_telemetry.py`, `CMakeLists.txt`; compatibility generation `src/compatibility.hpp.in` |
| Safety | `drone_project/safety_monitor/src/safety_monitor.cpp`, `include/safety_monitor/safety_policy.hpp`, `include/safety_monitor/safety_gate.hpp`, `msg/SafetyStatus.msg`, `config/safety_monitor.yaml` | Same package `test/test_safety_policy.cpp`, `test/test_safety_pipeline.py`, `launch/safety.launch.py` |
| Mission core | `drone_project/state_machine_manager/src/mission_machine.cpp`, `include/state_machine_manager/mission_machine.hpp`, `src/input_lease.hpp` | Same package `test/test_mission_machine.cpp`, `test/test_mission_node.py`, `config/mission.yaml` |
| Passive vs throw nodes | Same mission package `src/state_machine_manager.cpp`, `src/throw_launch_node.cpp`, `launch/mission.launch.py`, `launch/throw_sitl.launch.py` | `test/test_throw_node.py`, `test/test_throw_uncertain_response.py`; messages `MissionState.msg`, `StageFeedback.msg`, `NativeLaunchStatus.msg` under `msg/` |
| Model / release | `drone_project/simulation/config/drone.json`, `config/scenarios.json`, `tools/prepare_model.py`, `gz/ThrowRelease.cpp` | Same simulation root `test/test_model.py`; provisional measurements in `config/cad_inventory.json` |
| Scenario / acceptance | Same simulation root `tools/run_stack.py`, `tools/run_scenario.py`, `tools/run_suite.py`, `tools/evidence.py`, `tools/verdict.py`, `tools/native_observer.py` | `test/test_evidence.py`, `test/test_verdict.py`, `test/test_suite.py` |
| Qualified lab / clock | Same simulation root `tools/run_lab_validation.py`, `tools/probe_clock.py`, `tools/wsl_clock_session.sh`, `requirements-lab.txt` | `test/test_lab_gate.py`, `test/test_clock.py`; [reproduction guide](../qa/phase2b/SETUP.md) |
| Release admission / observations | Same simulation root `config/release_envelope.json`, `tools/release_envelope.py`, `tools/diagnostics.py`, `gz/ThrowDiagnostics.cpp` | `test/test_release_envelope.py`, `test/test_diagnostics.py`; [Phase 2C](../qa/phase2c/REPORT.md) |
| Vision / detection | `drone_project/vision/drone_vision/camera_gate.py`, `calibration.py`, `detection_contract.py` in that module directory | `drone_project/vision/test/test_vision.py`, `test/test_detection_contract.py`, `test/test_ros_integration.py`; package `config/` and `launch/` |
| Recording | Same vision module `recorder.py`, `recording_store.py`, `media_process.py` | Vision tests above; `drone_project/vision/config/recording.yaml` |
| CM5 schemas / compatibility | `deployment/cm5/schema.py`, `legacy_contract.json`, `h743_v2_1_18_contract.json`, `COMPATIBILITY.md`, `COMPATIBILITY_REPORT.md`, `build.sh`; root `H743_PX4_COMPATIBILITY_REPORT.md` | Same CM5 root `tests/test_schema_profiles.py`, `tests/test_h743_profile.py`, `tests/validate_profiles.sh`, `tests/validate_h743.sh` |
| CM5 runtime / activation | Same CM5 root `activation.py`, `health.py`, `run.sh`, `launch/onboard.launch.py`, `systemd/`, `config/` | `tests/test_activation.py`, `tests/test_deployment.py`, `tests/test_systemd.py`, `tests/test_passive_ros.py` |
| CI | `.github/workflows/phase85.yml` | Fast deterministic checks; extended manual trusted-main SITL on provisioned host |

## Files that travel together

- Official Nxt-Dual stable profile: `deployment/cm5/nxt_dual_1_18_contract.json`,
  `nxt_dual_1_18_message_delta.json` and `tests/test_nxt_profile.py` under that
  deployment directory, plus shared `schema.py`, adapter CMake/header and
  passive telemetry test. Update the [migration report](../PX4_STABLE_FIRMWARE_MIGRATION.md)
  and [CM4 runbook](../CM4_STABLE_DEPLOYMENT.md) with any pin/transport change.

- `DroneState` or PX4 schemas: adapter + firmware/profile verification + safety
  and mission consumers/tests; rebuild every affected message consumer.
- `SafetyStatus`/policy: safety policy and gate + adapter command authorization
  and mission consumers; update relevant denial/freshness regressions.
- Mission/feedback messages: core, both node wrappers and matching launch tests.
- Throw sequencing: coordinator + native observation, command contract and
  scenario evidence/verdict tests; consult Phase 2B findings before changing gates.
- Native observation: `NativeLaunchStatus.msg`, native observer and all throw test
  peers must share the same ABI. Query wall time and native age are independent;
  rebuild the mission package. Also see `test_throw_lost_response.py` and
  `test_throw_readiness.py` in its test directory.
- Scenario metrics/expectations: `run_scenario.py`, `evidence.py`, `verdict.py`,
  `run_suite.py` and their tests. Do not make expected failures pass by weakening
  evidence or terminal safety requirements.
- Camera calibration/TF or recorder schema: validators, configurations, producer/
  consumer and corresponding unit/integration tests; no flight permission implied.
- Deployment journal/schema changes: activation/health verification and recovery
  tests; inspect [deployment recovery findings](../qa/phase8_5/DEPLOYMENT_RECOVERY.md).

## Historical findings, not default search inputs

Read [PROJECT_STATUS](PROJECT_STATUS.md) to choose a report under `docs/qa/`.
Phase 2B also has read-only ULog decoders, a campaign summarizer and archive
verification scripts under `docs/qa/phase2b/`. Raw `evidence/` trees, generated
schemas, logs and archives are deliberately excluded from routine discovery.
Use the report's exact evidence reference when an unresolved claim needs checking;
never delete evidence or scan every ULog just to learn the architecture.
