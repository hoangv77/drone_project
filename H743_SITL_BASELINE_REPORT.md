# H743 reproducible passive SITL baseline

2026-12-16 America/Chicago / 2026-12-17 UTC. Branch:
`feature/h743-sitl-baseline`; base: published P0 remediation `53a88c7`.
Remote branches were fetched before changes. The original dirty checkout and
all other worktrees were preserved. No branches were merged; no physical
controller, serial device, motor, arming service or deployment service was used.

**Disposition:** pinned stable provisioning and fail-closed passive diagnostics
are implemented. The preserved development firmware passed the scoped passive
check. **PX4 1.18 SITL, full environment qualification, ARM64/LXD deployment and
flight acceptance remain unqualified.**

## Dependency decision

Firmware selection follows Agent 1's committed compatibility decision
[`dc49539`](https://github.com/hoangv77/drone_project/commit/dc49539), including
profile `h743_v2_px4_1_18_passive`. Its contract was inspected read-only and
coordination messages exchanged through the development chat. No competing
firmware pin or change to the audited throw-launch pin was introduced.

| Component | Stable candidate | Preserved rollback / tested installation |
|---|---|---|
| PX4 | v1.18.0, `935addf1d6bec6e955b155494a52e7eb4b750eb3` | `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`; `v1.18.0-beta1-1026-g97a3c7f017` |
| Board | Agent 1: `corvon_743v2_default`, identity pending | Stock simulated x500 only |
| px4_msgs | v1.18.0, `df266a085bee25557883dd387efcaee2d837f39c` | Regenerate from exact rollback firmware; release package is metadata template only |
| XRCE Agent | v2.4.2, `57d086216d01ec43121845d385894a25987f8a2c` | Separate retained v2.4.2 build; default home checkout is v2.4.3 (`73622810d984349b80bbac0ef55fc0b694d62222`) and was not used |
| XRCE client | v2 implementation, `711aef423edd1820347b866d1e4164832df35d04`; DDS v3 disabled | Same client revision; generated `boardconfig` confirms v3 disabled |
| OS / ROS | Ubuntu 22.04 / Humble | Ubuntu 22.04.5 x86_64, WSL2 kernel `6.18.58.1-microsoft-standard-WSL2` |
| Gazebo | Harmonic; checked reference version **8.15.0** | `gz-sim8-cli` / `libgz-sim8-dev`: `8.15.0-1~jammy` |
| DDS | Humble Fast DDS 2.6.x / Fast CDR 1.x, system libraries | Agent links `/opt/ros/humble/lib/libfastrtps.so.2.6` and `libfastcdr.so.1` |
| ROS packages | Captured, rather than silently assumed | rclpy `3.3.22-1jammy.20260907.213431`; rmw-fastrtps-cpp `6.2.10-1jammy.20260907.210327` |

Official [v1.18 release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.18.0)
and peeled Git tags establish the firmware/message revisions. The
[release setup script](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/Tools/setup/ubuntu.sh)
supports Ubuntu 22.04/24.04 and installs Gazebo Harmonic. The
[release ROS guide](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/docs/en/ros2/user_guide.md)
recommends Humble on Jammy and matching firmware schemas. Its generic Agent
example says 2.4.3, while the more specific
[DDS version-selection table](https://docs.px4.io/v1.18/en/middleware/uxrce_dds#version-selection)
selects **2.4.2 for Humble/Fast DDS 2.6, with DDS v3 unset**. The manifest follows
that row and Agent 1's decision.

The [manifest](drone_project/simulation/config/sitl_baselines.json) contains full
Git commits. [Git-object comparison](docs/qa/h743_sitl/evidence/upstream-comparison.json)
and [exact scoped diff](docs/qa/h743_sitl/evidence/upstream-changes.diff) show:

- `ubuntu.sh` is identical between the two firmware revisions.
- Stable requirements remove the development `pymavlink>=2.4.42` lower bound.
  Existing laboratory wheel pins remain unchanged.
- Stable Gazebo server configuration differs in wind/magnetometer systems;
  stock startup also sources `gz_env.sh` at a different stage. Each baseline
  therefore uses its own tracked server configuration and model/plugin paths.

These source pins and captured package inventories improve reproducibility;
they are **not a complete hermetic apt/wheel lock**. Upstream requirements and
apt repositories can change. A release runner still needs a retained image or
package mirror/wheelhouse and a verified build receipt. Existing cached binary
hashes alone cannot attest how those binaries were built.

## Implementation and retained behavior

- `baseline_env.py`: explicit baseline selection, new-directory provisioning,
  detached pinned checkouts/submodules, local Agent build using Humble DDS,
  firmware-derived message build, package inventories, logs and failure receipts.
  `--build-only` supports dependency installation between source staging and
  compilation without overwriting an earlier build result.
- Dependency preflight rejects wrong firmware/Agent identities, tracked source
  changes, incomplete/mismatched submodules, wrong Gazebo, wrong DDS major/
  series, missing libraries or missing ROS initialization. It records binary,
  cache and schema identities; it never upgrades firmware or installs packages.
- `passive_baseline.sh` creates a network namespace containing only loopback,
  sources the explicit overlay, selects Fast DDS and a unique Gazebo partition.
  `baseline_smoke.py` independently checks isolation before starting anything.
- The observer starts and supervises **Agent, Gazebo and PX4 separately**, with
  new runtime state and separate logs. It publishes no `/fmu/in/` messages,
  creates no command services, and rejects unexpected input writers/armed state.
  Foreign telemetry schemas are rejected before subscribing.
- Explicit `GZ_SIM_SERVER_CONFIG_PATH` selects
  `PX4/src/modules/simulation/gz_bridge/server.config`; inherited PX4/Gazebo
  overrides are discarded. This removes reliance on the user's `~/.gz` file.
- Status/position require one publisher, advancing nonzero source timestamps,
  bounded source age, bounded receipt gaps and fresh terminal samples. Gazebo
  time, translated PX4 wall stamps and host monotonic time remain distinct.
  Clock callbacks are snapshotted under a lock before the terminal clock read.
- Unexpected child exit, missing streams, interrupted runs, timeout, escalated
  shutdown or missing evidence cannot pass. Every output directory must be new.
  `environment_qualified` and `flight_qualified` stay false even on a successful
  passive check; this observer does not establish native-to-Agent mapping bounds.

Existing `run_sitl.sh`, `run_stack.py`, clock wrapper, throw physics, command
authorization, ACK correlation, readiness and flight verdicts are unchanged.
Legacy `legacy_1_14_passive` and audited `modern_px4` remain available.
The existing fast CI suite now runs on this feature branch; no hosted CI result
is claimed here.

## Executed checks and failures

All evidence is under [h743_sitl/evidence](docs/qa/h743_sitl/evidence).
The final [offline command/result record](docs/qa/h743_sitl/evidence/offline-checks-02.json)
contains the actual argv and exits; earlier results remain separate.

| Check | Result / scope |
|---|---|
| Focused baseline regressions | **10 passed** on Windows Python 3.14; [log](docs/qa/h743_sitl/evidence/focused-final-02.txt) |
| Full offline simulation/clock/diagnostic/verdict/supervisor suite | **77 passed** in existing pinned Linux laboratory Python environment; [log](docs/qa/h743_sitl/evidence/simulation-final-02.txt) |
| Python parse and Bash syntax | Passed; [record](docs/qa/h743_sitl/evidence/offline-checks.json) |
| Stable firmware/message definitions | All **261** exact release `.msg`/`.srv` definitions matched before build |
| Stable px4_msgs workspace build | **Exit 0**, one package built in 4 min 4 s; [result](docs/qa/h743_sitl/evidence/stable-message-build.json), [log](docs/qa/h743_sitl/evidence/stable-message-build.log); messages only |
| Cached rollback dependency preflight | Passed, including real localhost ROS/Fast DDS node initialization |
| H743 preflight against installed development firmware | **Expected exit 1**; [final result](docs/qa/h743_sitl/evidence/h743-preflight-unprovisioned-02.json) rejects `97a3…` when `935a…` is required. Host transport checks pass |
| `rollback-passive-01` | Interrupted failure: early clock subscriber was mistaken for a running world by stock startup. Logs retained; shutdown not clean |
| `rollback-passive-02` | Exit 1: 165 status / zero position samples, startup timeout. Explicitly supervised children shut down cleanly. User Gazebo server configuration lacked sensor systems |
| `rollback-passive-03` | Exit 0, 10-second diagnostic after selecting the tracked sensor configuration. Unwrapped WSL; not qualification |
| `rollback-passive-04` | Exit 1, 60-second wrapped diagnostic. Telemetry/host timing/shutdown passed; asynchronous terminal-clock snapshot race failed the Gazebo check. Retained unchanged |
| `rollback-passive-05` | **Exit 0**, corrected 60-second wrapped passive diagnostic; details below |
| `rollback-passive-06` | Exit 0, 10-second unwrapped diagnostic. Injector arrived after completion and sent no signal; this is not fault-injection coverage |
| `rollback-passive-07` | **Expected exit 1** after [owned Gazebo SIGTERM injection](docs/qa/h743_sitl/evidence/rollback-passive-07/injected-exit.json). Gazebo exited 0 before shutdown; supervisor rejected it and stopped the remaining children |

The final [smoke summary](docs/qa/h743_sitl/evidence/rollback-passive-05/smoke-summary.json)
contains **120 status samples, 3,002 local-position samples and 14,999 Gazebo
clock observations**, with 60.0097 seconds of complete observation. The host
window covered 76.8708 seconds including startup: maximum wall/steady step
0.0244 ms, offset change 0.0242 ms, sampling gap 52.102 ms. Telemetry timestamps
were advancing and within the unchanged two-second diagnostic limit; all
observed status samples were disarmed. All three children received only SIGINT;
Agent exited -2, Gazebo/PX4 exited 0. No flight-readiness inference is made from
the expected missing-GCS preflight warning.

[Wrapper output](docs/qa/h743_sitl/evidence/wrapper-passive-05.txt) records the
temporary NTP change and restoration. Subsequent inspection confirmed
timesyncd active and `timesync_implicit=Y`; no owned simulator/Agent remained.
The final [preflight](docs/qa/h743_sitl/evidence/rollback-passive-05/preflight.json)
records rollback PX4 binary SHA-256
`c1c03b8cb0fa24ffa9456da4a16f83619a53a0b2208cc2b6c4df937dfc08e420`
and retained Agent SHA-256
`40168f047e431242c316f9f85a2beef82faef97afaa990c63ccc355fe10e0e46`.

Raw ULogs, parameters and runtime data from every attempt are retained in each
trial's `runtime-evidence.tar.gz`, indexed by
[archive and file hashes](docs/qa/h743_sitl/evidence/runtime-archives.json).
Each `smoke.json.gz` preserves the verbatim raw telemetry/clock report; its
summary records both raw and compressed SHA-256 digests. JSON originals remain
local, alongside the compressed tracked copy.
Original runtime directories remain local and are excluded from Git; runtime
symlinks to external firmware directories are not archived. Earlier reports
from Phase 2B/P0 are historical context, not newly executed qualification.

## Reproduce in a provisioned Linux environment

Use a separate clean Ubuntu 22.04 environment with ROS Humble and no flight
devices. `REPO` is this branch, `ENV_ROOT` is a **new** Linux directory. The
following stable setup/build/full runtime sequence is supplied for execution;
the stable firmware/Agent build sequence was not executed in this session.

```bash
source /opt/ros/humble/setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=87 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
REPO=/path/to/drone_project
ENV_ROOT=/var/tmp/h743-sitl-NEW
TOOLS="$REPO/drone_project/simulation/tools"
python3 "$TOOLS/baseline_env.py" --baseline h743 setup --directory "$ENV_ROOT"

# In this separate build environment only: install the pinned source's official
# dependencies. Retain apt/pip logs and the image/package mirror used.
bash "$ENV_ROOT/px4/Tools/setup/ubuntu.sh" --no-nuttx
# In the separate build environment, provision system Agent dependencies:
sudo apt-get install -y ros-humble-fastrtps ros-humble-fastcdr \
  libspdlog-dev libasio-dev libtinyxml2-dev libssl-dev
# Match gz-sim8-cli and libgz-sim8-dev to 8.15.0-1~jammy from retained packages.
python3 "$TOOLS/baseline_env.py" --baseline h743 setup \
  --directory "$ENV_ROOT" --build-only
source "$ENV_ROOT/workspace/install/local_setup.bash"
python3 "$TOOLS/baseline_env.py" --baseline h743 preflight \
  --px4 "$ENV_ROOT/px4" --agent-source "$ENV_ROOT/agent" \
  --agent "$ENV_ROOT/agent/build/MicroXRCEAgent" --output /path/to/NEW-preflight.json
bash "$TOOLS/passive_baseline.sh" h743 "$ENV_ROOT/px4" "$ENV_ROOT/agent" \
  "$ENV_ROOT/agent/build/MicroXRCEAgent" "$ENV_ROOT/workspace/install" \
  /path/to/NEW-passive-output --receipt "$ENV_ROOT/build.json" --seconds 60
```

`setup --build` combines staging/building when dependencies are already
provisioned. Neither form runs an upstream installer automatically, changes an
existing PX4 checkout, installs the Agent globally, or modifies shell profiles.
Keep failed setup/build receipts and provision a new directory for a retry.

The exact executed final WSL command, from the isolated worktree in PowerShell:

```powershell
wsl -d Ubuntu-22.04 -u root -- bash /mnt/c/Users/hoang/.codex/worktrees/h743-sitl-baseline/drone_project/drone_project/simulation/tools/wsl_clock_session.sh --user hoang -- bash /mnt/c/Users/hoang/.codex/worktrees/h743-sitl-baseline/drone_project/drone_project/simulation/tools/passive_baseline.sh rollback /home/hoang/PX4-Autopilot /var/tmp/drone-phase7-agent-final/source /var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent /var/tmp/drone-phase2a-w1w4qy6u/install /mnt/c/Users/hoang/.codex/worktrees/h743-sitl-baseline/drone_project/docs/qa/h743_sitl/evidence/rollback-passive-05 --diagnostic-existing-build --seconds 60
```

For attempts 01–03 the same cached paths/domain were used with a manually
created `unshare -Urn` loopback namespace and `--seconds 10`; attempts 04–05 used
the restoring wrapper and `--seconds 60`. Each used its own output directory.
The first two were in-development launchers; their retained evidence must not
be relabeled as runs of the final corrected launcher.

The [command record](docs/qa/h743_sitl/evidence/executed-commands.json) also
records the preflights, stable message build and termination regression. The
injector matches the exact smoke output, direct parent PID and owned process
group before signaling. Initial matches refused to signal after completion
and while Gazebo's rewritten process title was unsupported; the corrected
match during attempt 07 produced the recorded failure.

The message-only build can be repeated offline from repositories containing
the pinned Git objects, without modifying those repositories:

```bash
python3 docs/qa/h743_sitl/build_messages.py \
  --firmware-git /path/to/PX4-Autopilot --messages-git /path/to/px4_msgs \
  --workspace /var/tmp/NEW-h743-messages
```

For rollback flight-safety testing, continue using the existing
[qualified lab workflow](docs/qa/phase2b/SETUP.md) with its unchanged firmware
guard and matching schemas. This new stock passive runner never replaces that
acceptance campaign.

## Remaining blockers and integration order

Only WSL2 x86_64 was available. No native Linux, ARM64, LXD or Docker executable/
qualifying runner was available in this session. Hosted CI has not been observed.
The installed PX4 binary is the development revision; **there is no built stable
PX4 SITL binary or stable full application overlay here**. Stable runtime,
stable simulator startup/shutdown and cross-package ROS tests are therefore
unexecuted, not passed. The scripts provide their reproduction path.

The 60-second rollback result qualifies only its stated passive observations.
It does not bound XRCE native-to-Agent clock conversion, validate guarded ACK
transactions, prove reliable startup under load, or satisfy flight acceptance.
Existing P0 mapping/recovery failures and all hardware release gates remain.
No expensive powered campaign or C++ application rebuild was required for these
additive scripts; the new message package build is reported separately.

Recommended review/integration order: preserve or integrate the P0 safety base
`53a88c7`, then Agent 1's compatibility commit `dc49539`, then this SITL change.
Resolve any cumulative-base differences in a separate integration branch and
run the new pinned stable build plus profile-appropriate consumer tests there.
Do not change `run_sitl.sh`/`run_lab_validation.py` to stable until the native
throw/command contract and new schemas receive their own review and qualified
simulation. Board identity, rewiring, ESC configuration and physical telemetry
remain hardware-dependent work outside this task.
