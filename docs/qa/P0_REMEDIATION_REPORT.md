# P0 reliability remediation

December 13, 2026. Development PC only. **P0 remains incomplete and flight
authorization remains closed.** Implemented fail-closed corrections to clock
replay, offline ACK proof and mission termination. No runtime ACK workaround,
physical command authority or powered-release envelope change was made.

Baseline: `2fed67a7344b6d7d7f09be00b11b0791ddb1a342`.
Final implementation: `cc604ab243dd12a7a4d7d20bb2210c6192c667b1` (recovery); test/CI candidate:
`f08f965ac01e27529bec102a5a168580e927ec3a`. Delivery documentation/evidence is
committed afterward; the delivery HEAD is provided in the completion message.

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

## Evidence, corrections and focused reproduction

Baseline focused checks passed: 5 ACK/pointwise-clock, 3 clock, 6 supervisor.
Logs: `p0/evidence/baseline-*.txt`.

| Reproduction | Before correction | Correction / after |
|---|---|---|
| Raw wall offsets +30 ms then -30 ms, derived step field zero | Clock replay passed despite a 60 ms step | Recompute steps from integer wall/steady samples; reject malformed/nonfinite raw clocks; 5 focused checks pass |
| Otherwise matching ACK across a +/-50.001 ms wall/steady discontinuity | Offline proof accepted; malformed intervals also raised an exception | Preserve 50 ms limit, validate intervals/request bounds; 8 focused ACK/pointwise-clock checks pass |
| ACK source watermark differs from actual dispatch wall time | Using the watermark as a clock anchor hid a discontinuity | Carry dispatch wall time separately; no receipt-time substitution |
| Abort with stale safety but fresh ground vehicle data | Immediate ABORTED | Require fresh agreeing ground safety before terminal completion |
| Recovery with safety reporting airborne, then vehicle failsafe | Premature ABORTED; recovery deadline never reached | Stay in RECOVERY, then bounded failed FAULT; reset denied |
| Precision landing with contradictory safety state | Mission reported SUCCEEDED | Remain unconfirmed and enter RECOVERY |

All three new pre-correction mission tests failed; final core has 42 passing
checks. Existing stale-safety tests now expect RECOVERY/FAULT instead of early
ABORTED. ABORTED with valid ground evidence still records an abort/failure,
never a successful flight recovery.

Both passive and throw node wrappers now invalidate cached vehicle/safety
inputs when their admitted sole writer is absent, replaced or ambiguous,
before timer decisions and operator controls. Discovery alone cannot restore
an invalidated input: a new admitted, advancing, fresh sample is required.
Start/reset and flight permissions explicitly require the safety input to
remain valid. Added core coverage and a disconnected ambiguous-writer operator
test exercise this boundary. DDS discovery is a trusted-graph consistency
check, not authentication or a guarantee of instantaneous physical disconnect
detection. Existing source-age limits and uncertain-command latches remain.

## Clock domains and environment

| Domain / mechanism | Evidence and scope |
|---|---|
| Windows realtime versus monotonic | New 60 s diagnostic passed: maximum step 0.0336 ms, offset change 0.0372 ms, gap 52.633 ms |
| Unwrapped WSL realtime versus monotonic | New 60 s diagnostic failed: step 2424.278 ms, offset change 4560.407 ms; maximum gap 54.686 ms. Guest NTP and implicit host synchronization were both active |
| Guest scheduling | The measured initial sampling gaps stayed below 200 ms; wall/steady steps, rather than missed samples, failed this window |
| Restoring WSL wrapper | Uses existing temporary single-authority wrapper; guest NTP restored afterward. Disconnected run results recorded below |
| Gazebo/native progression, XRCE filtering and serialization | Historical native-to-Agent disagreement remains established; no new live measurement or operating error bound in this task |
| Observation timing | Pointwise native-listener uncertainty remains scoped to that read. It cannot bound unrelated ACK generation or substitute for a validated clock-rate map |

The new Windows and guest probes overlap but do not map PX4 timestamps. The
unwrapped failure is consistent with the previously identified competing clock
authorities; it does not isolate every guest correction mechanism. No host
clock settings were changed. The 50 ms step, 50 ms cumulative change and
200 ms gap limits are unchanged. A short successful probe is not full SITL
qualification.

Available environment: Windows development PC, WSL2 Ubuntu 22.04 x86_64,
ROS 2 Humble and cached matching-profile workspaces. No dedicated native Ubuntu
runner or hardware was available. Reused the exact pinned PX4 checkout and
cached schema inputs; no PX4, ROS dependency or Agent rebuild/install.
The default Agent checkout is v2.4.3; the documented separate cache identifies
v2.4.2 in CMake provenance and is the applicable future diagnostic binary.
Both binary hashes and pinned replay package versions are in
[environment.txt](p0/evidence/environment.txt).

## ACK and recovery disposition

The actual PX4 adapter's strict timestamp fences and state-confirmation contract
are unchanged. The offline prototype still requires an independently witnessed
native transaction token and generation-time interval. Stock operational
messages do not establish those assumptions. Session/writer/address matching,
duplicates, delayed/reordered/stale/future/missing responses and same-command
replay remain covered by existing offline and ROS fixtures. The native echo
fixture remains diagnostic only; finite return-address reuse across sessions
does not provide operational uniqueness.

Rejected alternatives: accepting ACK receipt time as source time, widening
timestamp tolerances, replaying rejected ACKs as valid, clearing/retrying an
uncertain ARM, accepting mode or ACK alone, resetting through pending work,
changing propulsion/dynamics, or admitting unsupported releases. None supplies
the missing evidence. Missing or contradictory confirmation continues to fail.

Retained Phase 2B/2C adverse impact, armed FAULT and incomplete-command verdicts
remain failures. Historical later nominal success is not validation of these
new changes. The latest prior development campaign remains 0/5 qualified.
No new powered campaign was run: the runtime mapping/identity prerequisites
remain unresolved. Existing supervisor regressions retain SIGABRT and ensure
owned-child teardown on timeout; no unchanged teardown campaign was repeated.
The original native SIGABRT cause remains unresolved.

## Verification and limitations

| Executed check | Result |
|---|---|
| Final deterministic simulation, clock, ACK, observer, verdict and supervisor suite | 67 passed using cached pinned replay wheels; no skips |
| Final mission core | 42 passed, including 5 new safety regressions |
| Modern ROS/C++ package suites | 153 XML leaf test cases passed, zero failures/errors/skips |
| Legacy ROS/C++ package suites | 102 XML leaf test cases passed, zero failures/errors/skips |
| Separate modern passive launch/interlocks | 1 passed; all three children shut down cleanly |
| Separate legacy passive launch/interlocks | Failed: safety-monitor child exited -11 during intentional conflicting-writer shutdown; original failure retained |
| Retained historical ACK/native-echo/failure replay | 13 passed using canonical committed evidence bytes |
| Offline deployment with both exact firmware sources | 40 passed, 2 skipped: passive ROS overlay and real systemd user-manager case |
| Modern schema / incremental affected-package build | 272 schemas verified; adapter, safety and mission packages built |
| Legacy passive schema / incremental affected-package build | 184 schemas verified; adapter, safety and mission packages built |
| Hosted fast CI on f08f965 | [Run 49175371920](https://github.com/hoangv77/drone_project/actions/runs/49175371920) passed; syntax, simulation, retained failure, deployment and vision checks executed |
| Hosted extended SITL job | Skipped by preserved manual trusted-main gate; not a qualification pass |

Counts above are XML leaf cases, excluding CTest wrapper counts; historical
colcon totals use a different counting convention. All registered package tests
ran in a loopback-only Linux network namespace with no physical endpoints.
The legacy passive failure occurred after the monitoring/interlock observations
and is still a failed test. Its successful parent exit does not override the
child SIGSEGV. Overall integrated disconnected validation remains **failed**.

The wrapped idle probe passed over 60.001 s (step 0.0995 ms, cumulative change
0.1046 ms, gap 51.246 ms). The continuous disconnected workload probe passed
over 295.750 s (step 0.0897 ms, cumulative change 0.0970 ms, gap 54.122 ms),
and the existing lab coverage predicate confirmed the monitor covered workload
completion. These are guest timing diagnostics for these fixtures only.
The first wrapped harness's 0.153-second monitor is explicitly not coverage.
Guest NTP activity and `timesync_implicit=Y` were restored after execution.

The newly observed legacy safety shutdown SIGSEGV resembles the earlier CM5
audit's intermittent modern mission shutdown symptom, but no common cause is
established. The safety-monitor implementation is unchanged from this baseline.
One debugger-instrumented passive launch is retained separately for diagnosis;
the safety inferior exited normally and produced no crash stack. The diagnostic
fixture itself returned failure because its strict expected `safety_monitor`
process label became `gdb`. It is not counted as an acceptance pass and cannot
erase the original failure or establish reliable teardown. No speculative
safety-monitor lifetime or middleware change was made.

Preserved failed attempts: raw-checkout historical digest mismatch (Windows
CRLF conversion); an initial mission gtest invocation loaded the older installed
library; one unwrapped adapter authorization fixture failed; the first wrapped
harness stopped before ROS on `set -u` versus Humble setup. Their logs remain
separate. Exact committed historical bytes replay successfully in a scratch
export; neither historical evidence nor its expected digest was rewritten.
New P0 artifacts have byte-preserving Git attributes and a SHA-256 manifest.

## Remaining blockers and release review

| Gate | Remaining evidence |
|---|---|
| P0A native-to-Agent timing | Dedicated qualified native Ubuntu runner and repeated bounds at command/ACK generation through startup, slowdown and pause; guest wall-clock checks alone cannot supply this |
| P0B operational transaction identity | Trustworthy native identity plus event-time mapping and independently fresh confirming state across repeats/session replacement; the offline prototype and two-address diagnostic do not supply an operational protocol |
| P0C flight recovery | Fresh admitted nominal stabilization, timeout and operator-abort transitions after upstream command/timing prerequisites are met, with independent motion/contact and safe-terminal evidence |
| Historical simulator SIGABRT | Reproduced mechanism or symbolized full-lifecycle diagnostic evidence; existing successful teardown repetitions do not close the cause |
| Current passive shutdown SIGSEGV | Explain and correct the observed legacy safety-monitor child crash; package-suite passes and a successful parent launch exit cannot close this |
| Physical/ARM64 acceptance | Separate hardware evidence and independent safety review under unchanged release gates; unavailable in this development-PC task |

ROS interfaces, firmware pins, PX4 schema contracts, runtime adapter commands,
CM5 deployment files, flight model, propulsion and release envelope are unchanged
from the selected baseline. Both matching Humble profiles compile on x86_64;
this is not ARM64 execution. No physical endpoints were accessed. No new live
SITL or hardware acceptance is claimed. Keep all physical ARM/LAND/offboard and
physical throw authorization closed; legacy PX4 1.14.3 remains telemetry-only.

Evidence is in [p0/evidence](p0/evidence/), with build/fixture logs, raw clock
observations, XML, provenance, manifest and executed harness snapshots. Copy
the harness snapshots into `.phase6/p0/` to reproduce their recorded absolute
workspace paths on this PC. The canonical replay exports committed Git bytes
and does not change the original evidence. Use the existing
[native Linux runbook](phase2d/NATIVE_LINUX_SITL.md) for future qualification;
these fixture commands do not replace that campaign.
