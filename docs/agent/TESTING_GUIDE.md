# Select the smallest meaningful test set

Before an expensive check, identify what changed, affected contracts/consumers,
the smallest useful regression and the safety risks requiring expansion. Use
the relevant row below; do not execute every command in this document by default.
Report executed checks, skips and reasons, actual failures and remaining limits.

## Decision guide

| Change | Start with | Expand when |
|---|---|---|
| Markdown / agent instructions / search exclusions | Modified links/paths, line limits, diff formatting; verify source discovery and excluded evidence | No ROS build or SITL for documentation-only changes |
| Isolated pure helper or algorithm | Relevant test module / C++ gtest, syntax of changed executable files | New failure or affected consumer/contract requires more |
| Adapter code / compatibility | Matching-profile build + adapter launch regressions; schema verification for schema/profile changes | Authorization, ACK/source time or command semantics need safety/mission integration; live behavior needs qualified SITL |
| Safety policy / gate | Policy gtest and affected permission/denial regressions | Pipeline and command/mission consumers when their authorization changes |
| Mission core | Mission gtest | Node/throw tests for callback ordering, service handoff, freshness or recovery changes |
| Throw coordinator / model / acceptance logic | Matching throw, model or verdict regressions | Changed release/dynamics/command behavior or acceptance criteria require fresh qualified live trials |
| Vision / recording | Corresponding pure vision test module | ROS tests for camera/TF/message, node/process or bag/video integration changes |
| CM5 activation / health / schema | Relevant deployment tests, shell syntax if changed | Schema profile tests, passive ROS test, recovery/target validation for affected contracts; hardware evidence remains separate |

Interface/message changes require rebuilding affected packages and consumers.
Preserve required safety regressions even if expensive. A README change does not
justify a full flight campaign; a changed safety boundary cannot rely solely on
old passing results or syntax checks.

## Lightweight commands (Linux/WSL, repository root)

For official Nxt-Dual v1.18, set `PX4_NXT_SOURCE` to the exact release Git
source and `PX4_H743_MSGS_SOURCE` to the shared official v1.18 message source
when running deployment tests. Reuse `deployment/cm5/tests/validate_h743.sh`
with fourth argument `nxt_dual_px4_1_18_passive` for a clean matching-schema
consumer build, passive telemetry/refusal tests and disconnected launch. The
historical script name covers both stable board profiles. This does not execute
stable PX4 SITL or qualify native clocks/ACKs; see the
[migration report](../PX4_STABLE_FIRMWARE_MIGRATION.md) for separate gates.

Run only the relevant module; replace the filename with the affected test:

```bash
python3 -m unittest discover -s drone_project/simulation/test -p test_evidence.py -v
python3 -m unittest discover -s deployment/cm5/tests -p test_activation.py -v
PYTHONPATH=drone_project/vision python3 -m unittest discover -s drone_project/vision/test -p test_vision.py -v
git diff --check
```

Remove `-p` for a justified subsystem suite. These do not launch a flight
campaign by default. Some deployment/profile checks need PyYAML and provisioned
firmware; vision ROS tests require explicit `PHASE8_TEST_ROS=1`, deployment ROS
tests `CM5_TEST_ROS=1`, plus a sourced matching overlay/dependencies. Inspect skips;
an unexecuted ROS/firmware case is not a pass. Do not enable integration flags
or install dependencies unless those checks are required for the change.

## C++ packages and ROS integration

Use a prepared Ubuntu 22.04 / Humble workspace with matching `px4_msgs`; never
mix legacy and modern overlays or blindly discover packages under the whole
repository (which can include ignored worktrees/builds). This example is modern
SITL only; set the three paths and selected package to real provisioned values:

```bash
source /opt/ros/humble/setup.bash
export PYTHONNOUSERSITE=1 ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=71
REPO=/mnt/c/dev/drone_project
PX4_MSGS=/path/to/verified/px4_msgs
LAB_WS=/path/to/prepared/workspace
PACKAGE=state_machine_manager
cd "$LAB_WS"
colcon build --merge-install --base-paths "$PX4_MSGS" "$REPO/drone_project" \
  --packages-up-to "$PACKAGE" --cmake-args -DPX4_COMPATIBILITY_PROFILE=modern_px4
source install/local_setup.bash
colcon test --merge-install --base-paths "$PX4_MSGS" "$REPO/drone_project" \
  --packages-select "$PACKAGE" \
  --ctest-args -R test_mission_machine --output-on-failure
colcon test-result --verbose
```

Use `test_safety_policy` for the safety gtest; adapter `test_flight_mode`, safety
`test_safety_pipeline`, mission `test_mission_node`, `test_throw_node` or
`test_throw_uncertain_response` select their registered CTest launch tests.
Phase 2C adds `test_throw_lost_response` and `test_throw_readiness`. Its native
message ABI includes separate query time/native age; rebuild the mission package
before using the new observer or peers with an overlay. Do not mix old interfaces.
Omit `-R` for a justified whole-package check. Existing result trees can contain
older tests: report the current selected run rather than treating the aggregate
result as fresh full coverage. For standalone launch tests, use the established
package guide with matching overlay and isolation.

Reuse an unchanged, verified build. Source/test registration changes may require
reconfiguration; C++/interface changes require the affected build. `DroneState`
or permission contract changes normally affect all three C++ packages. The
passive legacy profile has different schema/test registration: use
[compatibility instructions](../../deployment/cm5/COMPATIBILITY.md), not this
modern example, to validate legacy behavior.
On WSL, use the documented clock wrapper for timing-sensitive ROS evidence too;
the commands above explain selection and do not themselves qualify host timing.

## Qualified simulation: only when justified

[Phase 2B setup](../qa/phase2b/SETUP.md) is the authoritative live workflow;
[Phase 2A setup](../qa/phase2a/SETUP.md) defines runtime/WSL clock prerequisites.
The command there runs `wsl_clock_session.sh` around `run_lab_validation.py` as
an unprivileged test user, with a provisioned Agent path and **new** output
directory. Do not substitute an unqualified bare WSL campaign for safety evidence.
Do not run concurrent PX4 stacks, sleep/resume or change clock authority during
qualification. The wrapper restores its temporary WSL settings.

The workflow records source hashes, schemas, build, ROS XML/current target
assertions, simulation tests, five fresh SITL cases, independent truth, native
logs and idle/workload clock measurements. A complete clean repeat took about
13 minutes on the recorded host; source/schema builds and live trials may take
longer elsewhere. Pure regressions are generally seconds; ROS launch suites can
take minutes. Use evidence and actual timing, not these estimates, for reporting.

Existing [Phase 2B results](../qa/phase2b/TEST_RESULTS.md) already establish the
unchanged nominal baseline and unresolved adverse/ACK mapping failures. Reuse
them only after checking source hashes, schema/profile, dependency/environment
compatibility and freshness scope; the runner supports hash-verified build reuse
where documented. Existing evidence cannot validate newly changed behavior.
Never rerun a campaign just to refresh unchanged results or make a report longer.
Keep unsafe outcomes as nonzero failures and preserve every failed attempt.
For the latest source-age/admission work, use [Phase 2C results](../qa/phase2c/TEST_RESULTS.md).
Its final runner rebuilds the changed package against hash-verified dependencies;
refusal assertions and disarmed diagnostic completion are not flight passes.

## CI and documentation maintenance

[CI workflow](../../.github/workflows/phase85.yml) defines deterministic checks
and a separate manual trusted-main extended job on a provisioned SITL host.
Focused local checks do not waive required CI or release gates. For docs-only
work, validate relative links/file references and search exclusions locally;
do not run ROS builds, integration suites or simulations. Refresh context only
when architecture, test selection or verified project status materially changes.
