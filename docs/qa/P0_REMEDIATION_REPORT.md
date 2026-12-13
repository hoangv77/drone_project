# P0 reliability remediation

Work in progress, December 13, 2026. Development PC only. Flight and physical
throw authorization remain closed. Baseline:
`2fed67a7344b6d7d7f09be00b11b0791ddb1a342`.

## Reviewed proposals

| Published branch | Tip | Result and reuse decision |
|---|---|---|
| main | 0a82c99 | Phase 2C runtime plus wiring documentation; no newer P0 runtime fix |
| codex/development-stack-remediation | 2fed67a | Selected cumulative baseline; 156 modern/104 legacy historical ROS checks; campaign clock windows passed, 0/5 flight scenarios qualified |
| codex/development-sitl-clock-ack | 09b8a60 | Ancestor; reuse isolated clock probe, pointwise native interval and offline ACK prototype; no validated runtime mapping correction |
| codex/development-sitl-safety-qualification | ba71a7d | Ancestor; reuse readiness, supervisor and replay guards; guest gaps and live ACK mapping still failed |
| codex/development-preflight-sitl | a75b2ce | Ancestor; reuse adapter lifecycle traces and observer; accepted native ACKs did not establish transactions |
| codex/cm5-software-only-audit | dfd837f | Reviewed safety freshness and software test findings; corresponding runtime fixes already in selected baseline; no deployment modification |
| codex/software-audit-integration | f245440 | Reviewed retained-evidence, vision and deployment-test proposals; corresponding relevant fixes already incorporated; no tracker scope expansion |
| codex/phase8-5-safety-remediation | cf4191f | Ancestor; preserve release gates and passive interlocks |
| audit/phase2d-vision-validation | d249eaf | Reviewed offline timing/recovery findings; reuse existing retained-evidence replay rather than merge duplicate implementations |

The remediation tip still equals the December 11 reference. No branches merged.
Historical results describe their own revisions/environments and are not new runs.
See [prior remediation](DEVELOPMENT_STACK_REMEDIATION_REPORT.md),
[preflight](DEVELOPMENT_PREFLIGHT_REPORT.md), [clock analysis](phase2c/CLOCK_ANALYSIS.md),
[recovery findings](phase2b/RECOVERY_FINDINGS.md) and
[release gates](phase8_5/RELEASE_GATES.md).

## Evidence and hypotheses

Baseline focused checks passed: 5 ACK/pointwise-clock, 3 clock, 6 supervisor.
Logs: `p0/evidence/baseline-*.txt`.

Investigate offline wall/steady discontinuity acceptance using a fabricated
fixture with a >50 ms change and an otherwise matching ACK. Investigate mission
termination using disarmed/landed vehicle state with stale, missing or
contradictory safety and source disappearance within the existing lease.
Expected behavior is RECOVERY then bounded FAULT unless fresh agreeing evidence
arrives. No timing tolerance, command authority or release input will be widened.
