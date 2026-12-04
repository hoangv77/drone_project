# Verified project status

Snapshot: December 3, 2026. This context was created from `origin/main` at
`46d9933`, which includes Phase 2B completion `8e1f444`.

Historical phase reports describe their own revisions/sessions. Later verified
findings supersede earlier blockers only within the same scope; test counts are
not permanent release guarantees. New agents should check relevant history and
report summaries before revisiting an investigation.

## Implemented and investigated

| Work | Current interpretation | Authoritative entry point |
|---|---|---|
| PX4 interface, safety, passive mission core | Implemented; guarded commands are available only under appropriate modern configuration | [Interface](../../drone_project/README.md), [safety](../../drone_project/safety_monitor/README.md), [mission](../../drone_project/state_machine_manager/README.md) |
| Phase 6 modern throw SITL | Implemented with provisional model; not hardware qualification | [Simulation guide](../../drone_project/simulation/README.md) |
| Phase 7 CM5 passive deployment | Implementation exists; ARM64/onboard acceptance remains unverified | [Compatibility](../../deployment/cm5/COMPATIBILITY.md), [release gates](../qa/phase8_5/RELEASE_GATES.md) |
| Phase 8 vision/recording and Phase 8.5 remediation | Implemented pipeline/storage and scoped hardening; tracker/precision landing and hardware validation remain gated | [Vision](../../drone_project/vision/README.md), [remediation](../qa/phase8_5/REMEDIATION_SUMMARY.md) |
| QA Phase 1 | Unsafe exit-zero verdicts hardened; adverse recovery and clock problems identified | [Report](../qa/phase1/REPORT.md), [results](../qa/phase1/TEST_RESULTS.md) |
| QA Phase 2A | Qualified WSL sessions, fixture and runtime issues addressed; then blocked at native preflight | [Report](../qa/phase2a/REPORT.md), [setup](../qa/phase2a/SETUP.md) |
| QA Phase 2B | Preflight startup and ARM handoff corrected; full nominal throw demonstrated; investigation/reporting complete | [Report](../qa/phase2b/REPORT.md), [results](../qa/phase2b/TEST_RESULTS.md), [requirement comparison](../qa/phase2b/REQUIREMENTS.md) |

## Latest recorded Phase 2B repeat

- Clean build: 272 schemas, 142 ROS checks and 28 simulation tests passed.
- Nominal throw, no-release timeout and operator abort passed.
- Unfavorable orientation impacted and ended in armed FAULT; below-threshold
  release ended disarmed/landed but command confirmation failed.
- All five cases executed with fresh terminal sources. Clock/environment gates
  passed; the safety suite correctly exited 1. WSL settings were restored.
- The earlier operator-abort readiness timeout is retained; the fresh repeat
  exercised and passed the actual abort. Do not replace either recorded result.

## Known causes: consult findings before collecting raw evidence

| Question | Verified finding / unresolved boundary | Read first |
|---|---|---|
| Initial PX4 preflight failure | Native GNSS/barometer calibration transient raced first-ready startup; continuous readiness dwell added without bypassing checks | [Preflight cause](../qa/phase2b/PREFLIGHT_ROOT_CAUSE.md) |
| Armed lockdown followed by premature recovery | ARM service/native status can precede aggregate pending=false; confirmation now waits for bounded handoff | [ARM handoff cause](../qa/phase2b/ARM_HANDOFF_ROOT_CAUSE.md) |
| LAND ACK_TIMEOUT despite actual LAND | Delivered accepted ACK source stamps precede dispatch; native DDS timesync shows mapping lag after release. Trigger remains unresolved; preserve replay guards | [Recovery findings](../qa/phase2b/RECOVERY_FINDINGS.md) |
| Adverse-orientation recovery | Contact occurs in under a simulated second, before the 15-second stabilization timeout; release orientation teleport limits physical interpretation | [Recovery findings](../qa/phase2b/RECOVERY_FINDINGS.md) |
| WSL clock instability | Competing host/guest authorities; wrapper qualifies one measured session and restores prior settings, not a permanent host fix | [Phase 2A report](../qa/phase2a/REPORT.md) |

## Next work and release limits

[Phase 2C proposals](../qa/phase2b/PHASE2C_PLAN.md) cover DDS/native clock mapping,
a supported release envelope and observable orientation fixture, real contact/
rotor diagnostics, bounded feasible recovery, advancing-old sample checks,
permanent service-reply loss and measured geometry/propulsion/wing readiness.
These are proposals, not already implemented or passing experiments.

Physical PX4 1.14.3 remains passive. Hardware telemetry, ARM64 deployment,
identity/transport, operator reconciliation and independent failsafe/flight
validation remain subject to [release gates](../qa/phase8_5/RELEASE_GATES.md).
Do not infer current hardware message delivery or flight readiness from simulator
results or unsaved conversational claims. Tracker/precision-landing integration
has no newly verified completion here.
