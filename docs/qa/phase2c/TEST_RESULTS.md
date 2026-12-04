# Phase 2C validation record

Baseline `c622991`, branch `codex/phase2c-throw-recovery`. Source manifests and
patches distinguish modified code from the baseline; full-build input hashes
are the binding record. Physical firmware and hardware tests are not used.

## Focused before/after checks

| Check | Result and scope |
|---|---|
| Before: real adapter, 80 ms translated ACK lag | 45 checks passed, including deliberate ACK_TIMEOUT despite ACCEPTED and active LAND; dispatch guard retained |
| Before: unchanged throw binary + new old/future attitude tests | 14 tests, 2 expected failures: advancing-old and future attitude could permit progression; idle/workload clock qualified |
| Focused corrected throw node | 18 tests passed: old/future native/attitude, repeats, held inversion, native/telemetry loss, delayed handoff and existing recovery bounds |
| Delayed ARM reply | Passed: uncertainty stops progression/reset/retry, late reply cannot launch, eventual grounded completion separately verified |
| First permanent-loss test attempt | Assertions reached FAULT/no retry, but mock teardown hung; run failed/timed out and was retained; not counted as passed |
| Permanent-loss + wing-readiness rerun | Both completed and passed functionally; timing qualification failed because workload observation was 59.960 s, below the unchanged 60 s minimum |
| Pure simulation regressions | 37 tests passed, including the 35-row admission matrix, source-age parser, diagnostics coverage, contact preservation and unchanged model properties |
| Gazebo plugins | Both release and read-only diagnostics libraries compiled successfully |

The short-run clock probe itself reported stable timing, but a stable 59.960 s
sample is not a qualified 60 s run. The runner now leaves startup margin without
weakening the gate. Final full qualified tests provide the current timing-bound
regression result; isolated successes above do not override failed qualification.

## Source-matched validation chronology

| Evidence directory | Executed result and qualification |
|---|---|
| `qualified-campaign` | Clean intermediate build: 272 schemas, 153 ROS checks, 37 pure checks, 17 target markers; zero ROS errors/failures/skips. Nominal/timeout/abort pass then-current verdict; adverse/below inputs refused pre-START. Clock qualified 747.251 s, max wall/monotonic divergence 8.310 ms. Incorrect contact-topic wiring yielded no contact messages; insufficient for final contact acceptance |
| `contact-corrected-trials` | Corrected contact wiring/verdict; compiled prototype source reused, four Python-only input changes recorded by hash. Powered nominal passes with contact/motion evidence; adverse/below disarmed diagnostic drops capture contact and remain failed flight verdicts. Clock qualified 159.457 s, max divergence 0.0764 ms |
| `contact-corrected-controls` | Timeout and actual operator abort pass with observed contact sensor and disarmed terminal states. Clock qualified 100.420 s, max divergence 0.0691 ms |
| `final-qualified` | Final native-age/query-wall interface rebuilt. 272 schemas reverified, 75 mission ROS checks and 37 pure checks pass, all 15 state markers execute. First nominal expires readiness without START; stale terminal sources make environment validation false. Adverse/below refuse pre-START; timeout/abort pass. Clock qualified 472.641 s, max divergence 0.1091 ms. Suite exits 1 |
| `final-nominal-recheck` | Same final code/build: preflight ACK_TIMEOUT, safe ABORTED before ARM/release; accepted command-401 wire ACK seen, exact rejecting predicate unknown. Clock qualified 60.993 s, max divergence 0.0856 ms |
| `adapter-trace-contract` | Adapter-only dispatch/rejection logging rebuilt; all 45 real-adapter checks pass with qualified clock. No replay/freshness/identity tolerance change |
| `final-ACK-diagnostic` | Final mission + rebuilt adapter: nominal flight passes, all three requests confirmed, fresh airborne armed LOITER, no pending/failsafe, motion coverage and contact sensor observed, no post-release contact observed. Clock qualified. No ignored ACK captured; repeat does not resolve earlier timeout or prove startup reliability |

The first full build and contact-corrected runs used an intermediate native-age
prototype that subtracted native duration from query wall time. Review removed
that unproven domain conversion. Those 153 checks are **not** represented as a
full current-source test run. Final validation rebuilds the mission package with
26 unchanged dependency inputs hash-verified; the later adapter overlay rebuilds
12 source inputs and reruns its 45 checks. Unchanged safety dependencies and their
earlier successful tests are reused explicitly. [Final provenance](evidence/FINAL_PROVENANCE.json)
records binaries, environment and the sole post-final-build source delta (rebuilt
adapter logging). Exact intermediate/current input snapshots are preserved in
`evidence/source-snapshots/` and bound by manifests.

Latest nominal measured peak is 7.304 m, detection +0.761 s, coordinator stable
+3.823 s and independent truth stable +3.837 s. See [recovery analysis](RECOVERY_ANALYSIS.md)
for timing-domain and contact limitations. Every failed earlier attempt remains
in its original record. Skips are not silently promoted to executed flight tests.

Unsafe/unsupported cases keep the old flight verdict requirements. The separate
`policy_refusal_verified` field is a no-launch observation, not flight success.
The default suite still returns nonzero if those required flight cases do not
execute/pass; no historical unsafe result is relabeled as a successful throw.

## Matrix and diagnostic coverage

`evidence/envelope-matrix.json` records all 35 planned inputs, expected/observed
admission, source hashes and explicit absence of PX4 execution. It covers heights
0.6/1.2/2.0 m, upward speeds 4.9/5.0/5.1/6.5 m/s, sideways/downward directions,
held roll/pitch 0/0.3/1.2/2.8 rad, nonzero angular inputs and unknown/unlatched
wings. Only the exact reference plan is admitted. These are software refusals,
not 35 powered experiments or measured aerodynamic limits.

Targeted disarmed drops use a hash-matched existing build under the clock wrapper
to audit the old adverse/below-threshold fixture and contact/rotor observations.
Their diagnostic completion, unsafe contact and failed flight verdicts must be
reported separately. Full Cartesian powered sweeps, physical flight, real latch/
aircraft calibration and forced-disarm experiments are skipped because conditions
are unsupported or outside the authorized simulator scope.

## Reproduction

Use the pinned dependencies and WSL wrapper in [Phase 2B setup](../phase2b/SETUP.md),
with a **new Phase 2C output directory**. Never run concurrent PX4 stacks.

```powershell
wsl -u root -e bash drone_project/simulation/tools/wsl_clock_session.sh `
  --user hoang -- python3 drone_project/simulation/tools/run_lab_validation.py `
  --output docs/qa/phase2c/evidence/new-qualified-campaign `
  --agent /var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent
```

Replace host-specific user/Agent paths with provisioned equivalents. For a
focused contract run, wrap `docs/qa/phase2c/run_contract_checks.py --workspace
<matching-build> --output <new-path> <specific-test-files>` the same way. For
disarmed drops, wrap `run_diagnostic_drops.py --build-evidence <qualified-path>
--output <new-path>`; it checks every current/staged build-input hash first.

Replay compact historical clock evidence with `clock_replay.py`; analyze raw
current metrics with `analyze_diagnostics.py`. Never overwrite prior output.

For the recorded efficient rebuild, `run_final_validation.py --dependencies
<qualified-campaign> --output <new-path>` verifies unchanged dependencies before
building/testing the mission package. It intentionally refuses changed dependency
inputs; after the adapter change, use a fresh full build or provide the separately
rebuilt, source-matched overlay for targeted runs:

```text
run_diagnostic_drops.py --build-evidence <final-qualified> --output <new-path>
  --nominal-only --adapter-overlay <rebuilt-adapter-workspace>
```

Run these under the same WSL clock wrapper. The committed runners never treat
diagnostic completion as overall flight acceptance. Final NTP state is restored
and no PX4/Agent/operator/observer children remain.

## Evidence preservation

`evidence/RAW_EVIDENCE_MANIFEST.json` indexes every original evidence file by
relative path, byte count and SHA-256, plus the verified archive hash. The archive
retains complete sample arrays, native ULogs, failed attempts, generated models,
ROS XML/logs, clock records and source snapshots. Git-visible `sitl.json` and
long clock sample arrays are compacted only after archive readback verification;
their archive pointer restores the exact originals. Raw live trial trees also
remain locally. Session console logs are under `evidence/sessions/`.
