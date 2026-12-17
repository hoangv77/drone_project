# CM5 and flight-controller health diagnostics

Date: 2026-12-16 (America/Chicago). Branch: `feature/hardware-health-diagnostics`.
Base: fetched `origin/main` at `ab99c44`. No physical controller, CM5, UART, ESC,
flashing or actuation was accessed. No development branches were merged.

## Design and supported diagnostics

Inspected `safety_monitor` policy/node, normalized `DroneState`, existing `/diagnostics`
usage in vision, CM5 `health.py`, onboard graph guard and recorded QA limitations.
The safety monitor remains the authority for permissions. The bounded verifier
remains a verifier. New observation runs **inside the existing onboard graph-guard
node/process**, without an additional daemon, safety node or raw PX4 subscription.

`hardware_health.py` separates injected OS collection, pure interpretation,
normalized telemetry freshness, durable evidence and ROS presentation. The graph
guard publishes standard `diagnostic_msgs/DiagnosticArray` on `/diagnostics`.
It creates no command publishers, service clients or actuator interfaces.
Safety permissions, source freshness, command handling and message ABIs are unchanged.

| Diagnostic | Evidence and interpretation |
| --- | --- |
| CM5 undervoltage | Read-only `vcgencmd get_throttled`; current bit 0 = error; historical bit 16 = warning; zero means firmware did not report that event, not measured rail voltage |
| CPU throttling | Separate current/historical frequency-cap, throttled and soft-temperature-limit bits; generic throttling alone does not identify a thermal cause |
| CPU temperature | Configured thermal sysfs measurement, finite/range checked; temperature source must be verified on the target |
| Boot/service continuity | Persisted boot ID compared across process starts; distinguish same-boot service restart from changed boot epoch; reboot cause remains unknown |
| Serial availability | Stat/permission checks only, no open/read/write/probe; absent/non-character/inaccessible devices reported; accessible device does not establish link health |
| DDS / PX4 loss | Separate normalized `/drone/state` communication from PX4 status/flags freshness; one publisher, advancing source time, wall and monotonic freshness required |
| Battery | Missing/stale/nonfinite/out-of-range measurement is unknown; report fraction, PX4 warnings, and configurable warning/error levels |
| Estimator/sensors | Existing normalized position/velocity/global/home invalid flags and aggregate critical failure; no invented per-sensor attribution |
| Unsupported | FC 5 V rail, ESC temperature/RPM/current and IMU disagreement explicitly unknown; existing normalized contract carries none of these validated measurements |

Unknown uses `DiagnosticStatus.STALE` (3), not OK. Missing providers, permission
errors, malformed output and the 0.5-second firmware-query timeout produce unknown
measurements. After communication was observed, loss is error while dependent
measurements become unknown. Legacy battery telemetry remains unavailable.
Read-only diagnostics cannot grant a safety permission.

## Thresholds, configuration and persistence

`install.sh` preserves an operator-owned `/etc/drone/hardware-health.json`.
The launch falls back to versioned `config/hardware-health.json` when that file is
absent; `health_config:=PATH` selects an explicit file for isolated tests.
Defaults:

- CPU warning 75 C / error 85 C. This gives warning margin before the CM5's
  documented thermal-management region; these are diagnostic thresholds, not
  substitutes for firmware thermal management or target measurements.
- Battery warning fraction 0.30 / error 0.10, aligned with existing safety launch
  and emergency fractions. Flight-phase safety policy still owns its separate
  0.20 flight threshold. PX4 battery fault warnings also produce error.
- OS sample maximum age 3 seconds; normalized telemetry timeout 0.5 seconds,
  matching the existing safety state timeout. Negative/future, stale or repeated
  source time cannot establish fresh data. Clock changes can require observer
  restart; this does not relax the PX4 adapter's independent timestamp guards.

Thresholds must be finite and ordered; timeout bounds are validated. Temperature,
boot ID and `vcgencmd` paths are configurable. Verify that host data exposed inside
LXD belongs to the intended CM5; container boot-ID virtualization may describe a
container restart rather than a host reboot. A read-only, identified host boot-ID
file may be selected with `boot_id_path`. Do not broaden device privileges merely
to eliminate unknown diagnostics. Unavailable host power telemetry stays unknown.

Existing stack `StateDirectory=drone-runtime` provides persistent writable storage
at `/var/lib/drone-runtime/health`. Evidence includes UTC and monotonic timestamps,
boot ID, provider/source ages, observed faults and unavailable sources. The latest
JSON snapshot is written by fsync + atomic replace + directory fsync. A nonblocking
writer lock prevents concurrent launches corrupting history. Changes/startups and
a 60-second heartbeat append fsynced JSONL; two 2 MiB history segments are retained,
plus latest snapshot. Export them before retention rotates older events. A torn
last JSONL line after actual power loss must be retained and treated as incomplete.
No power-cut durability qualification was performed.

Storage failures publish an evidence error and retain the prior atomic snapshot.
Invalid prior evidence reports unknown continuity. First observation cannot prove
absence of earlier reboots. A changed boot ID proves a changed epoch, not that
undervoltage caused it or that it was unexpected. Events never sampled before a
power loss cannot be reconstructed. The diagnostic history is not a crash-proof
external flight recorder.

## CORVON 743v2 power-rail limitations

The [official board documentation](https://docs.px4.io/main/en/flight_controller/corvon_743v2)
describes analog BAT1/BAT2 channels and missing 5 V/system-power rail sensing.
The pinned v1.18.0 source
[board_config.h](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/corvon/743v2/src/board_config.h)
defines battery voltage/current ADC inputs. Its
[board defaults](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/corvon/743v2/init/rc.board_defaults)
already set a supply-check circuit breaker because rail sensing is absent.
This task changes no firmware parameters or safety checks. Battery sensing cannot
verify CM5 supply, FC 5 V rail stability or ESC thermal/RPM behavior. Actual board
identity, wiring, analog scaling and measured rail performance remain unverified.
Documented dual IMUs do not imply that disagreement metrics are published through
the current ROS/DDS contract.

The [Raspberry Pi firmware API](https://www.raspberrypi.com/documentation/computers/os.html#get_throttled)
documents current and historical throttle bits. The
[CM5 datasheet](https://pip-assets.raspberrypi.com/categories/944-raspberry-pi-compute-module-5/documents/RP-008180-DS-7-cm5-datasheet.pdf)
describes thermal management around 85 C. Those documents establish interpretation;
they do not establish availability inside this particular untested LXD deployment.

## Validation commands and results

Native local WSL Ubuntu 22.04 / ROS Humble on **x86_64**, no ARM64 qualification.

```bash
python3 -m unittest discover -s deployment/cm5/tests -p test_hardware_health.py -v
source /opt/ros/humble/setup.bash
source /home/hoang/drone-px4-compat-20261117/modern_px4/install/local_setup.bash
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=87 CM5_TEST_ROS=1 \
  python3 -m unittest discover -s deployment/cm5/tests -p test_hardware_health_ros.py -v
```

Pure provider/interpretation/evidence suite: **15 passed**. It covers normal and
unknown data, undervoltage/current and historical throttle bits, thermal limits,
stale/future samples, missing/denied serial paths, battery loss/fault/thresholds,
source replay and publisher ambiguity, estimator faults, same/different boot
restarts, rotation, corrupt evidence, concurrent writers and storage failure.

Real local DDS with mocked normalized messages: **1 passed**. It proves diagnostic
publication, unknown unavailable OS measurements, critical failure, fresh state,
communication loss, stale battery and persisted evidence, and observes no FMU input
publishers. The reused `DroneState.msg` interface hash matched current source:
`3fc3563c4867bd90c7458685b4676b5f6306b97e41383f6b892abdfffce93934`.

Development checks exposed and corrected these issues: a rotation
fixture did not exceed its configured size, so it was changed to explicitly force
rotation; Humble's diagnostic level field requires a one-byte value rather than a
Python integer, corrected in the publisher and verified through DDS. No safety
assertion or freshness gate was relaxed.

The first full regression also caught a missing temporary-fixture import; its
output is retained as `docs/qa/hardware_health/tests.txt`. The next run exposed
the custom ROS context/default-executor mismatch in the new launch callback;
`tests-final.txt` retains that failure. The graph guard now owns an explicit
`SingleThreadedExecutor` tied to its own context and shuts it down on close.
The corrected disconnected launch passed in 10.307 seconds; see
[launch evidence](docs/qa/hardware_health/passive-launch.txt).

Fresh current-source native build: **3 packages succeeded in 6 min 32 sec**.
Safety and mission emitted only the expected unused profile-variable CMake
warnings. `BUILD_TESTING=OFF` means this build is not a C++ unit-test execution.
The reused px4_msgs dependency belongs to the historical modern firmware pin
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`; this is not an H743/v1.18 ARM64 build.
The actual commands were:

```bash
source /opt/ros/humble/setup.bash
source /home/hoang/drone-px4-compat-20261117/modern_px4/install/local_setup.bash
REPO=/mnt/c/Users/hoang/.codex/worktrees/hardware-health-diagnostics/drone_project
BUILD=/mnt/c/Users/hoang/.codex/visualizations/2026/12/17/01a281bb-e4a2-7852-a1ed-1793b12316b7/health-ros-build
cd "$BUILD"
CMAKE_BUILD_PARALLEL_LEVEL=2 MAKEFLAGS=-j2 colcon --log-base log build \
  --build-base build --install-base install --merge-install --executor sequential \
  --base-paths "$REPO/drone_project/px4_interface_node" \
  "$REPO/drone_project/safety_monitor" "$REPO/drone_project/state_machine_manager" \
  --cmake-args -DBUILD_TESTING=OFF -DPX4_COMPATIBILITY_PROFILE=modern_px4 \
  -DCMAKE_BUILD_TYPE=Release
source "$BUILD/install/local_setup.bash"
cd "$REPO"
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=87 CM5_TEST_ROS=1 \
PX4_COMPATIBILITY_PROFILE=modern_px4 \
PX4_LEGACY_SOURCE=/mnt/c/dev/drone_project/.phase6/compat-validation/vendor-firmware \
PX4_MODERN_SOURCE=/home/hoang/PX4-Autopilot \
PX4_MODERN_COMMIT=97a3c7f01793e2b0b9e5a30425b8e88e69741f27 \
GIT_NO_LAZY_FETCH=1 python3 -m unittest discover -s deployment/cm5/tests -v
```

Full-suite result: **53 discovered, 52 passed, 1 opt-in systemd skip**
in 43.371 seconds, no failures. The final depth-one telemetry queue avoids
backlog when the graph-guard observer runs slower than state publication; both
ROS checks were rerun after that QoS adjustment: **2 passed in 7.303 seconds**;
see [final ROS output](docs/qa/hardware_health/ros-final.txt). The command was
`CM5_TEST_ROS=1 PX4_COMPATIBILITY_PROFILE=modern_px4 python3 -m unittest discover -s deployment/cm5/tests -p "test_*ros.py" -v`
with the same sourced overlays, localhost setting and domain 87 as above. Captured output is
[the final regression record](docs/qa/hardware_health/tests-verified.txt).
Shell syntax, Python compilation, JSON parsing, modified Markdown links and
`git diff --check` passed. No C++ policy regression/flight campaign was required
for this diagnostic-only change; the disconnected launch still verifies the
existing read-only service interlocks. Systemd behavior is validated separately
on the deployment branch, not counted as a health-branch pass.

## Changed files and integration

- `deployment/cm5/hardware_health.py`: OS providers, interpretation, source-age
  checks, storage and ROS observer.
- `config/hardware-health.json`, `launch/onboard.launch.py`: configuration and
  integration in the existing graph guard.
- `install.sh`: diagnostic-msgs dependency and preserved default configuration.
- `tests/test_hardware_health.py`, `test_hardware_health_ros.py`,
  `test_passive_ros.py`: mocks, real local DDS and passive launch checks.
- `.gitattributes`, CM5 README, this report and QA output: portability and handoff.

Push only `feature/hardware-health-diagnostics`; final chat handoff identifies the
commit SHA. Recommended order: reviewed firmware/schema compatibility, then
`feature/h743-cm5-deployment`, then this branch. Preserve both sets of installer
changes and the strict environment parser. This branch does not independently
fix the base branch's unbounded systemd restart policy; the deployment branch does.

Physical validation still requires confirmed controller/carrier identity, measured
regulator rails under load, thermal behavior, vcio/sysfs availability and permissions,
host/container boot-ID semantics, battery scaling, actual DDS reconnect/loss behavior
and controlled evidence-storage/power-loss tests. ARM64 builds, real sensor
disagreement, ESC instrumentation and flight qualification were not executed.
No SITL flight campaign was run: permissions, command paths and flight behavior
were unchanged. Existing release gates remain in force.
