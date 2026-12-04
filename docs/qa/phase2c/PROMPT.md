# Phase 2C — Throw-Launch Recovery and Safety Validation

**Repository:** `hoangv77/drone_project`  
**Baseline:** Latest `main` (`c622991` at the start of this task)  
**Development branch:** `codex/phase2c-throw-recovery`

## Objective

Continue development from Phase 2B and improve the safety, reliability, and recoverability of the PX4 throw-launch system in simulation.

Phase 2B successfully restored nominal throw launch, resolved the PX4 preflight startup issue, and fixed the ARM handoff race.

However, the complete safety suite remains unsuccessful because unfavorable-orientation recovery and below-threshold command confirmation are not fully resolved.

The objective of Phase 2C is to:

1. Investigate and correct PX4/ROS acknowledgment timestamp inconsistencies.
2. Define and enforce a defensible throw-launch safety envelope.
3. Improve recovery behavior for unfavorable release conditions.
4. Expand targeted tests for different throw angles, heights, velocities, and failure conditions.
5. Preserve all existing safety requirements and prevent unsafe outcomes from being classified as successful.

**Do not optimize for passing tests by weakening safety checks or manipulating simulator physics.**

---

## Phase 0 — Preparation and efficient context loading

1. Check Git status and fetch the latest changes from `origin/main`.
2. Create the development branch without overwriting local modifications.
3. Read `AGENTS.md`.
4. Read only the relevant sections of:
   - `docs/agent/PROJECT_STATUS.md`
   - `docs/agent/ARCHITECTURE.md`
   - `docs/agent/FILE_MAP.md`
   - `docs/agent/TESTING_GUIDE.md`
   - `docs/agent/SAFETY_CONSTRAINTS.md`
   - `docs/qa/phase2b/REPORT.md`
   - `docs/qa/phase2b/RECOVERY_FINDINGS.md`
   - `docs/qa/phase2b/PHASE2C_PLAN.md`

Use these documents as the authoritative starting point.

Do not recursively scan the entire codebase, dump large logs, or rerun Phase 2B simulations without a specific reason.

Identify the smallest relevant set of source files and tests for each investigation.

Before making changes, produce a concise implementation plan describing the identified failure mechanisms, proposed modifications, necessary tests, and safety implications.

---

## Phase 1 — Investigate PX4 acknowledgment and timestamp mapping

### Background

Phase 2B observed LAND acknowledgments accepted by native PX4 but rejected by the ROS command adapter because their translated source timestamps preceded their corresponding request-dispatch timestamps.

The recorded discrepancy was approximately 80 ms.

Native LAND mode entry occurred, but the adapter correctly rejected the stale confirmation.

### Tasks

1. Trace timestamp generation and translation through PX4, Micro XRCE-DDS, ROS 2, and the command adapter.
2. Review the relevant Phase 2B logs and retained timing evidence.
3. Determine whether the discrepancy originates from clock-offset filtering, synchronization delays, event timing, or another confirmed mechanism.
4. Distinguish PX4 native timestamps, ROS receipt time, translated source time, and monotonic command deadlines.
5. Reproduce the failure with a focused deterministic test before implementing changes.
6. Implement the minimum correction justified by the evidence.

### Safety requirements

Preserve:
- Command source identity validation
- Timestamp freshness and anti-replay checks
- Command-to-acknowledgment correlation
- Bounded retries and timeouts
- Post-command PX4 state verification
- Existing authorization requirements

Never accept an acknowledgment merely because its result is `ACCEPTED`.

A command is successful only when the correct response and required newer PX4 state are confirmed.

**Deliverable:** Documented root cause, focused regression test, and justified correction if established.

---

## Phase 2 — Define the supported throw-launch envelope

### Background

The current throw-launch detector uses speed and descent conditions but does not independently establish whether the drone has sufficient height, suitable orientation, manageable angular velocity, or mechanically deployed wings for recovery.

The existing simulation uses provisional drone mass, inertia, propulsion, and geometry.

### Tasks

Define the supported release envelope using:

- Release height
- Translational velocity and direction
- Initial roll, pitch, and yaw
- Angular velocity
- Available recovery altitude and time
- Flight-controller readiness
- Estimator and telemetry freshness
- Manual wing deployment and latch assumptions

Evaluate the existing nominal configuration:

- Height: 1.2 m
- ENU velocity: `[0.4, 0, 6.5]` m/s
- RPY: `[0.08, -0.05, 0]`

Treat these as the current tested scenario, not universally proven safety thresholds.

Review the proposed additional scenarios in `PHASE2C_PLAN.md`.

### Implementation requirements

1. Establish measurable supported conditions before introducing new thresholds.
2. Identify conditions that cannot be reliably observed before a throw.
3. Define explicit operator readiness requirements where sensors are unavailable.
4. Reject unsupported pre-release conditions when detectable.
5. Preserve native PX4 preflight and throw detection.
6. Do not introduce physical flight authorization.

If a release condition cannot be verified, document the limitation rather than inventing a successful safety check.

**Deliverable:** A supported-envelope specification with explicit assumptions, rejection conditions, and testable acceptance criteria.

---

## Phase 3 — Improve adverse-orientation recovery

### Background

Phase 2B demonstrated that an unfavorable-orientation throw can result in ground impact before the current 15-second stabilization timeout.

The existing simulation fixture also changes orientation nearly instantaneously, limiting its physical realism.

### Tasks

1. Reproduce the recorded unfavorable-orientation failure using existing evidence and targeted simulation where needed.
2. Compare estimator attitude, simulator ground truth, motor demand, PX4 flight mode, and impact timing.
3. Determine the earliest observable indicator that successful stabilization is no longer feasible.
4. Investigate bounded recovery actions using the actual PX4 mode and actuator response.
5. Evaluate whether LAND can produce a physically feasible recovery in the available time.
6. Separate command acceptance from confirmed mode entry and actual flight behavior.

### Simulation improvements

Add read-only diagnostics for:

- Ground/contact events and impulses
- Rotor or joint velocities where supported
- Actual attitude versus estimated attitude
- Altitude and vertical speed
- Motor demand versus observed response
- Time between release, detection, recovery, and contact

Audit the release fixture to distinguish an instantaneous pose change from a physically plausible angular throw.

Do not tune mass, inertia, thrust, or fixture behavior solely to make adverse scenarios pass.

### Safety requirements

- Never force-disarm an airborne or motor-unlocked drone.
- Never automatically retry an uncertain ARM command.
- Preserve existing command and telemetry freshness checks.
- Keep unsafe terminal states classified as failures.
- If a scenario is physically unrecoverable, document and reject it rather than forcing a passing result.

**Deliverable:** Improved recovery logic where evidence supports it, realistic diagnostics, and documented unrecoverable conditions.

---

## Phase 4 — Expand targeted regression testing

Implement a deterministic test matrix covering the existing baseline and justified additional conditions.

### A. Nominal and release-envelope tests

Test representative combinations of:

- Existing nominal throw
- Release heights of 0.6, 1.2, and 2.0 meters
- Vertical velocities around the native 5.0 m/s detection boundary
- Sideways and downward release directions
- Different initial roll/pitch orientations
- Angular-rate variations

Use the exact proposed matrix in `PHASE2C_PLAN.md` where supported.

Do not assume every orientation or velocity is recoverable.

### B. Communication and command tests

Include:

- Delayed acknowledgments
- Missing acknowledgments
- Acknowledgments from previous transactions
- Accepted acknowledgments without active mode changes
- Permanently lost service replies
- Reordered or future-dated telemetry
- Advancing but stale source timestamps
- Interrupted telemetry streams

Ensure no stale, unrelated, or uncertain command result can authorize progression.

### C. Safety and operator readiness

Include:

- Manually deployed and latched wings
- Unknown wing readiness
- Unlatched wing condition
- Aborted launch
- Launch timeout
- Unrecoverable orientation
- Insufficient recovery height

Unknown readiness must not be treated as verified readiness.

Tests must distinguish software decisions from physical properties that the simulator cannot validate.

---

## Phase 5 — Efficient validation

Follow `docs/agent/TESTING_GUIDE.md`.

Use the smallest meaningful tests first:

1. Pure unit tests for new guards and timestamp handling.
2. Relevant ROS 2 package tests.
3. Integration tests for affected command and safety contracts.
4. Targeted SITL scenarios for changed flight behavior.
5. Full qualified SITL regression only when needed for safety acceptance or changed flight behavior.

Use the documented WSL clock-qualification workflow for timing-sensitive simulations.

Reuse verified builds and historical evidence only when source hashes, dependencies, firmware revision, compatibility profile, and relevant behavior remain unchanged.

Never treat historical results as fresh validation of modified behavior.

For every test, record:
- Scenario and configuration
- Source revision and relevant hashes
- Expected behavior
- Observed PX4 behavior
- Command acknowledgments and state transitions
- Safety verdict
- Logs and evidence paths

A test must fail when the drone impacts unsafely, enters an unresolved armed FAULT, or lacks required evidence.

Do not hide test failures by changing success criteria.

---

## Phase 6 — Documentation and handoff

Create:

`docs/qa/phase2c/`

Include:

- `REPORT.md` — implementation summary and findings
- `TEST_RESULTS.md` — tests executed, passed, failed, and skipped
- `RELEASE_ENVELOPE.md` — supported throw conditions and limits
- `CLOCK_ANALYSIS.md` — acknowledgment/source-clock findings
- `RECOVERY_ANALYSIS.md` — recovery behavior and remaining risks
- `PHASE2D_PLAN.md` — remaining justified work

Update `docs/agent/PROJECT_STATUS.md` and other agent-context files only where verified information materially changes.

Keep reports concise. Store large evidence separately and link to it rather than copying raw logs into documentation.

---

## Hard constraints

- Physical PX4 1.14.3 remains `legacy_1_14_passive`.
- Do not enable physical arming, motor control, or throw launch.
- Keep modern PX4 SITL separate from physical firmware.
- Preserve safety-monitor permission gates and command authorization.
- Do not weaken acknowledgment, freshness, replay, or source checks.
- Do not alter simulator physics simply to produce passing tests.
- Do not delete failed evidence or misclassify unsafe outcomes.
- Do not merge or push automatically.
- Do not run unnecessary full-repository scans or full test suites.

## Completion criteria

Phase 2C is complete only when:

1. The timestamp discrepancy is explained with evidence and corrected where justified, or explicitly remains a documented blocker.
2. A supported release envelope is defined with measurable limits and assumptions.
3. Adverse-orientation behavior is physically and operationally characterized.
4. New safety and timing regressions execute and report truthful results.
5. Existing nominal behavior remains intact.
6. Unsafe or unsupported conditions fail closed.
7. All changes are documented with reproducible evidence.

If any acceptance criterion remains unmet, report Phase 2C as incomplete or blocked rather than claiming success.

## Final response

Provide a concise summary of:

- Root causes established
- Code and configuration changes
- Tests executed and results
- Unresolved safety blockers
- Updated documentation
- Next recommended development phase

Keep all changes isolated on `codex/phase2c-throw-recovery` for review. Do not merge or push automatically.