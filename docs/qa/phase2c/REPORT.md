# Phase 2C — recovery and safety validation

Baseline: `c622991`; branch: `codex/phase2c-throw-recovery`. No merge or push.
Scope is modern pinned PX4 SITL only; physical PX4 1.14.3 remains passive.

## Established and implemented

- The ACK discrepancy is explained by native/Gazebo versus Agent-wall clock
  divergence and smoothed DDS offset lag. A focused real-adapter regression
  reproduces the 80 ms source-old ACK refusal. No replay/freshness workaround is
  justified: the mapping remains a blocker. [CLOCK_ANALYSIS](CLOCK_ANALYSIS.md)
- The coordinator now validates native/attitude source age, publisher identity
  and progression; invalid advancing, repeated and future samples cannot renew
  leases. Attitude expiry after unlock enters bounded RECOVERY immediately.
- Startup wing readiness defaults to unknown, requires explicit manual deployed/
  latched attestation and is read-only. Unstable held attitude also refuses START.
  Permanent ARM reply loss remains latched through FAULT without a new command.
- The harness admits only the measured nominal fixture plan and supported
  no-release controls; unsupported plans fail closed before mission start.
  [RELEASE_ENVELOPE](RELEASE_ENVELOPE.md) states the assumptions and limits.
- Read-only contact and body/joint-motion diagnostics expose actual contact,
  rotor response and the old pose-step limitation. They do not alter aircraft
  physics or grant command authority. [RECOVERY_ANALYSIS](RECOVERY_ANALYSIS.md)

## Acceptance: incomplete

[TEST_RESULTS](TEST_RESULTS.md) records 75 final mission ROS checks, 45 rebuilt
adapter checks, 37 pure checks and 272 schema verifications. All pass within their
recorded scope. The latest clock-qualified powered nominal passes: fresh terminal
airborne armed LOITER, no pending command/failsafe, independent motion coverage
and no observed post-release contact. Earlier final-source readiness expiry and
preflight ACK_TIMEOUT remain failures; a successful repeat does not prove reliable
startup or correct the clock mapping.

| Requested criterion | Disposition |
|---|---|
| 1. Timestamp explanation/correction or explicit blocker | Historical mapping lag established; deterministic refusal reproduced. Correction remains blocked; newer live timeout predicate was not captured |
| 2. Measurable supported envelope | Partial: exact reference-plan admission and explicit assumptions; no measured powered height/angle/rate recovery envelope |
| 3. Physical and operational adverse characterization | Partial: historical powered failure plus new unpowered contact/rotor/pose evidence; pose teleport and uncalibrated model prevent physically faithful powered recovery characterization |
| 4. Executed truthful timing/safety regressions | Satisfied within recorded scope; failures and unqualified timing retained |
| 5. Existing nominal behavior | Latest final-source nominal passes; earlier availability/confirmation failures remain unresolved |
| 6. Unsupported/unsafe conditions fail closed | Detectable plans/readiness/source faults refuse or recover; unsafe contact and uncertain ARM never pass |
| 7. Reproducible documentation/evidence | Source snapshots, manifests, raw archive, failed runs and reproduction commands retained |

The full safety suite remains unsuccessful. The 35-row input matrix is admission
coverage, not 35 flights; diagnostic-drop completion is not powered recovery
success. No process exit, ACK or mode label alone establishes flight safety.

ACK mapping/startup reliability, a physically observable angular fixture, a
measured recoverable envelope and calibrated contact/propulsion evidence remain
unresolved. See [PHASE2D_PLAN](PHASE2D_PLAN.md). No physical flight authorization,
firmware change, permissive ACK workaround or aircraft-physics tuning was made.
The [physical contract audit](evidence/model-contract.json) compares all eight
case inputs and three complete generated model/world/parameter contracts to the
baseline; only observational additions differ. [Final provenance](evidence/FINAL_PROVENANCE.json)
binds binaries/dependencies to the clean pinned firmware and records restored WSL
clock settings. No simulation processes remain running.
