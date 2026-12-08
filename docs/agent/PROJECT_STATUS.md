# Verified project status

Snapshot: December 3, 2026. Phase 2C development is based on `c622991`, including
Phase 2B completion `8e1f444`; changes remain isolated for review.

Historical phase reports describe their own revisions/sessions. Later verified
findings supersede earlier blockers only within the same scope; test counts are
not permanent release guarantees. New agents should check relevant history and
report summaries before revisiting an investigation.

## Implemented and investigated

| Work | Current interpretation | Authoritative entry point |
|---|---|---|
| PX4 interface, safety, passive mission core | Implemented; guarded commands are available only under appropriate modern configuration | [Interface](../../drone_project/README.md), [safety](../../drone_project/safety_monitor/README.md), [mission](../../drone_project/state_machine_manager/README.md) |
| Phase 6 modern throw SITL | Implemented with provisional model; not hardware qualification | [Simulation guide](../../drone_project/simulation/README.md) |
| Phase 7 CM5 passive deployment | Phase 7B typed passive transport and controlled restart verified on ARM64. Sustained and recovery gates remain open | [Compatibility](../../deployment/cm5/COMPATIBILITY.md), [release gates](../qa/phase8_5/RELEASE_GATES.md) |
| Phase 8 vision/recording and Phase 8.5 remediation | Implemented pipeline/storage and scoped hardening; tracker/precision landing and hardware validation remain gated | [Vision](../../drone_project/vision/README.md), [remediation](../qa/phase8_5/REMEDIATION_SUMMARY.md) |
| QA Phase 1 | Unsafe exit-zero verdicts hardened; adverse recovery and clock problems identified | [Report](../qa/phase1/REPORT.md), [results](../qa/phase1/TEST_RESULTS.md) |
| QA Phase 2A | Qualified WSL sessions, fixture and runtime issues addressed; then blocked at native preflight | [Report](../qa/phase2a/REPORT.md), [setup](../qa/phase2a/SETUP.md) |
| QA Phase 2B | Preflight startup and ARM handoff corrected; full nominal throw demonstrated; investigation/reporting complete | [Report](../qa/phase2b/REPORT.md), [results](../qa/phase2b/TEST_RESULTS.md), [requirement comparison](../qa/phase2b/REQUIREMENTS.md) |
| QA Phase 2C | Source-age/wing-readiness guards, plan admission and read-only diagnostics implemented; broad recovery acceptance incomplete | [Report](../qa/phase2c/REPORT.md), [results](../qa/phase2c/TEST_RESULTS.md), [envelope](../qa/phase2c/RELEASE_ENVELOPE.md) |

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

Phase 2C's final affected-package validation passes 75 ROS checks and 37 pure
simulation checks, reusing hash-verified unchanged dependencies. Query wall time
and native sample age are separate fields; unknown/native-old or stale/future
queries fail closed. The first final nominal trial did not reach START because
continuous readiness expired; a repeat safely aborted on preflight ACK_TIMEOUT.
The rebuilt adapter passes 45 checks, and the latest instrumented nominal passes
with fresh airborne LOITER and contact/motion evidence. It did not reproduce the
earlier ACK rejection; failures and all repeats remain in the report.
This is not an all-pass safety campaign or a new physical qualification.

| Question | Verified finding / unresolved boundary | Read first |
|---|---|---|
| Initial PX4 preflight failure | Native GNSS/barometer calibration transient raced first-ready startup; continuous readiness dwell added without bypassing checks | [Preflight cause](../qa/phase2b/PREFLIGHT_ROOT_CAUSE.md) |
| Armed lockdown followed by premature recovery | ARM service/native status can precede aggregate pending=false; confirmation now waits for bounded handoff | [ARM handoff cause](../qa/phase2b/ARM_HANDOFF_ROOT_CAUSE.md) |
| LAND ACK_TIMEOUT despite actual LAND | Delivered accepted ACK source stamps precede dispatch; native DDS timesync shows mapping lag after release. Trigger remains unresolved; preserve replay guards | [Recovery findings](../qa/phase2b/RECOVERY_FINDINGS.md) |
| Adverse-orientation recovery | Contact occurs in under a simulated second, before the 15-second stabilization timeout; release orientation teleport limits physical interpretation | [Recovery findings](../qa/phase2b/RECOVERY_FINDINGS.md) |
| WSL clock instability | Competing host/guest authorities; wrapper qualifies one measured session and restores prior settings, not a permanent host fix | [Phase 2A report](../qa/phase2a/REPORT.md) |
| Native/attitude source-age gap | Phase 2C rejects old/future/repeated data and unknown native age; expired attitude after unlock enters recovery without forced disarm | [Clock/source-age analysis](../qa/phase2c/CLOCK_ANALYSIS.md) |

## Next work and release limits

[Phase 2D proposals](../qa/phase2c/PHASE2D_PLAN.md) address unresolved DDS/native
mapping, a physically observable angular fixture, a measured recoverable envelope,
contact/rotor calibration and operator-assisted permanent-uncertainty resolution.
Phase 2C tests permanent reply loss through FAULT without retry/reset, and adds
contact/rotor observations; it does not establish a general powered recovery
envelope. The 35-row planned-input matrix records software refusals, not 35 flights.

Physical PX4 1.14.3 remains passive. NxtPX4v2 and its reported
`HKUST_NXT_DUAL` identity align with the public vendor target added in the
immediate child of the reported hash. Exact image provenance, sustained
monitoring, lifecycle recovery and independent failsafe/flight validation
remain open. [Build verification](../qa/cm5_firmware_audit/NXTPX4V2_BUILD_VERIFICATION.md) · [Release gates](../qa/phase8_5/RELEASE_GATES.md)
Do not infer current hardware message delivery or flight readiness from simulator
results or unsaved conversational claims. Tracker/precision-landing integration
has no newly verified completion here.
