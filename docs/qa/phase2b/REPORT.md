# Phase 2B — PX4 preflight and nominal SITL restoration

Completion review: December 3, 2026, America/Chicago. Base: `d358f21`.
Branch: `codex/phase2b-px4-preflight`. Development remains separate from `main`;
no push or merge is performed. The recovered [original prompt](PROMPT.md) and
[requirement comparison](REQUIREMENTS.md) define this phase's scope.

The preflight blocker is corrected and a complete nominal throw is demonstrated
in retained campaign2. Adverse-orientation recovery still fails and is not
flight-ready. The original run hit its usage limit after dispatching campaign2;
the campaign's final files were nevertheless saved. This completion review
finishes the missing comparison, native recovery analysis, reports and evidence
packaging, and reruns the qualified workflow in `completion-campaign`.

The fresh repeat passes all **272 schema checks, 142 ROS checks and 28 simulation
tests**. Nominal throw, launch timeout and operator abort pass. Unfavorable
orientation and below-threshold command confirmation remain failures. All five
cases execute with fresh terminal sources; measured clock/environment gates
pass, while the suite correctly exits 1 for flight safety. No Phase 2B
implementation, investigation or reporting deliverable remains outstanding;
the documented recovery/clock-mapping limitations are Phase 2C work.

## Confirmed causes and corrections

1. **Native calibration/startup race.** The world GNSS datum is 488 m MSL while
   the pressure sensor initially references world Z. Native automatic
   GNSS/barometer calibration changes calibrated altitude during the first
   readiness window; PX4's estimator correctly fails the height innovation
   check. RUN_PREARM_CHECKS acceptance does not mean the later health check
   passed. The unchanged native probe reproduces failure and recovery.
   [The root-cause record](PREFLIGHT_ROOT_CAUSE.md) was committed before code.
2. **Minimum startup correction.** `run_scenario.py::startup_ready` and
   `evidence.py::ReadinessDwell` require ten continuous healthy, fresh LOITER
   seconds after mode readiness, resetting on failure or an observation gap,
   within a 90-second bound. Ordinary guarded preflight still executes.
   Regression tests exercise interrupted and restarted dwell qualification.
3. **Independent ARM handoff race.** A native armed-lockdown sample and service
   response can arrive before aggregate pending=false. Early confirmation
   previously removed the mission core's bounded pending wait and entered
   RECOVERY. The [before-fix reproducer](ARM_HANDOFF_ROOT_CAUSE.md) fails only
   the new ordering test against the unchanged binary. `ThrowLaunchNode::tick`
   now confirms only after local, service/state and aggregate pending flags
   settle, with fresh drone/native state. The existing 2.5-second handoff bound,
   uncertain-command latch and mission permission checks remain intact.

## Nominal and recovery evidence

Campaign2 nominal reaches PREFLIGHT → ARMED_WAITING → THROW_LAUNCH → STABILIZE
→ successful STANDBY, retaining airborne LOITER. Three command completions have
accepted ACKs and post-command PX4 state. Native ULog shows armed lockdown,
speed detection, then fall detection and motor unlock. Independent Gazebo truth
confirms an upward trajectory, continuous pose coverage and stable airborne
flight. This satisfies the nominal sequence rather than relying on process exit.

The adverse case reaches native LAND but impacts before the 15-second
stabilization timeout and ends in armed FAULT. Accepted LAND ACKs are delivered
to ROS with translated source stamps older than dispatch, so the adapter
correctly refuses confirmation. Native DDS timesync records show a filtered
offset lag after release; the trigger for that shift remains unresolved.
See [recovery findings](RECOVERY_FINDINGS.md) for exact timestamps, motor demand,
attitude/fixture limits, below-threshold behavior and remaining safety gaps.

## Validation and reproducibility

[TEST_RESULTS.md](TEST_RESULTS.md) records each qualified campaign, including
unsafe and incomplete trials. [SETUP.md](SETUP.md) gives the clean workflow,
read-only decoders and evidence reconstruction commands. The raw archive and
`RAW_MANIFEST.json` preserve all collected files and their SHA256 values; every
archived member is read back and verified. Small Git-visible summaries link
to the original full traces in the archive. Live raw trial directories are
retained as well.

`completion-base-comparison.json` verifies unchanged normalized contents for
the model configuration, scenario inputs, model preparation, release plugin,
PX4 command adapter, safety monitor and its configuration. Source hashes and
schema verification bind each build to its recorded application source.
Native PX4 remains pinned to `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`.

## Changed files and remaining work

The isolated code changes are the startup dwell, asynchronous ARM confirmation
guard, LAND fault/timing and handoff regressions, plus their qualified-run target
markers. Supporting changes add preflight/recovery decoders, reproducible review
summaries, evidence archiving, setup, original prompt and completion reports.
The two pre-change root-cause commits and subsequent fixes remain separately
reviewable in branch history.

Physical PX4 1.14.3 firmware, `legacy_1_14_passive`, flight-command permissions,
freshness/ACK requirements, model physics and the manually deployed wing
assumption are unchanged. This phase establishes a modern simulator nominal
baseline, not physical flight approval or robust arbitrary-orientation recovery.

[Phase 2C](PHASE2C_PLAN.md) should first investigate source-clock mapping and
define a supported release envelope/observable orientation fixture. It also
needs actual contact and rotor diagnostics, bounded dynamically feasible
recovery, advancing-old sample checks, permanently lost reply reconciliation,
and measured model/wing readiness evidence. Unsupported conditions and unsafe
terminal states must continue to fail the suite.
