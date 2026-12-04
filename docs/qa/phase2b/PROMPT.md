# Phase 2B — Resolve PX4 Preflight Failure and Restore Nominal SITL

Repository: `hoangv77/drone_project`



Base commit: `d358f21`



Create a separate development branch. Do not merge or push changes automatically.

## Context

Phase 2A successfully stabilized the WSL test environment and passed 138 ROS checks and 26 simulation tests.



However, all five fresh PX4 SITL scenarios aborted before arming.



PX4 acknowledged RUN_PREFLIGHT_CHECKS with ACCEPTED but subsequently reported `pre_flight_checks_pass=false`, causing the ROS interface to reject progression with PREFLIGHT_FAILED.



The physical drone uses PX4 1.14.3 and the enforced `legacy_1_14_passive` profile. Do not modify or enable physical flight commands.

## Task 1 — Investigate PX4 preflight

1. Review `docs/qa/phase2a/REPORT.md`, `TEST_RESULTS.md`, and the retained evidence.
2. Inspect the PX4 ULogs and event timelines from the five blocked trials.
3. Trace `Commander.cpp` and the relevant health-check logic at the pinned modern SITL commit.
4. Determine precisely why `pre_flight_checks_pass` transitions from true to false.
5. Examine estimator, sensor, position, arming, mode, and timing evidence.
6. Distinguish confirmed causes from speculative causes.
7. Document the root cause before changing parameters or code.

## Task 2 — Implement the minimum justified correction

- Fix the underlying software, startup sequence, fixture, or configuration issue once verified.
- Do not bypass health checks.
- Do not fabricate telemetry.
- Do not weaken the existing safety monitor, command authorization, timestamp, or ACK requirements.
- Keep all changes specific to the modern SITL testing environment where appropriate.

## Task 3 — Validate a complete nominal throw

Run a fresh trial demonstrating:

1. Successful PX4 preflight.
2. Valid command acknowledgment and post-command telemetry.
3. Armed waiting with native throw lockdown.
4. Verified simulated release.
5. Native throw detection.
6. Motor unlock and stabilization.
7. Stable LOITER with fresh telemetry.
8. Correct mission state and terminal verdict.

Preserve complete logs, PX4 ULogs, model hashes, and simulator ground truth.



Do not claim success based solely on a command ACK or process exit code.

## Task 4 — Reinvestigate recovery

After establishing the nominal baseline:

- Reproduce unfavorable-orientation behavior.
- Examine recovery command timing and actual PX4 mode entry.
- Investigate motor response, altitude, body orientation, and contact.
- Test LAND rejection, delayed response, and stale sensor data.
- Identify unresolved safety blockers.

Do not automatically force-disarm airborne vehicles or clear uncertain ARM commands.

## Task 5 — Regression and documentation

Run the full Phase 2A qualified test workflow and all relevant additional tests.



Provide:

- Confirmed preflight root cause
- Code/configuration changes with justification
- Nominal SITL validation results
- Recovery investigation findings
- Updated test evidence
- Remaining blockers and recommended Phase 2C tasks

Preserve legacy firmware compatibility and the physical telemetry-only restriction.



All development must remain reviewable before merging.
