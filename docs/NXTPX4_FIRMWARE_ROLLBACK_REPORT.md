# NxtPX4 firmware compatibility rollback

## Selected baseline

| Item | Evidence |
| --- | --- |
| Application base | `f0dafd9` (latest `origin/main` fetched on December 21, 2026) |
| Default deployment profile | `legacy_1_14_passive` |
| Historical controller | MicoAir NxtPX4v2, reported console identity `HKUST_NXT_DUAL`, PX4 1.14.3 |
| Firmware source | [Minderring/PX4-Autopilot](https://github.com/Minderring/PX4-Autopilot/tree/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c) |
| Exact firmware Git commit | `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` |
| Legacy schema lock | `deployment/cm5/legacy_contract.json`, SHA-256 `42afc0861cfe9af03f0b64721e89e3484e8725012720de6360d007c98e213aef` |
| DDS mapping SHA-256 | `80d9694d11a3ea1961e112b7ec1540d24dab07c0473a8a56c398d5fd12437e96` |
| Firmware XRCE client Git link | `4248559f3b111155c783e524e461ccc83e768103` |
| Companion userspace | ARM64 Ubuntu 22.04, ROS 2 Humble, Micro XRCE-DDS Agent v2.4.2; Humble Fast DDS/Fast CDR |

The vendor commit was fetched directly and its 184 message files and DDS
mapping matched the historical lock byte-for-byte. The lock is identical in
`fe4c220`, the pre-H743 parent `ab99c44`, and current main. Historical
[compatibility validation](../deployment/cm5/COMPATIBILITY_REPORT.md) and
[wiring evidence](DRONE_WIRING_REFERENCE.md) independently associate the legacy
profile with the reported controller and working passive transport.

The source commit contains the `micoair_h743-v2_default` board target with
board ID 1178 and XRCE client enabled. It also contains other MicoAir targets.
The board tree does not establish an exact `HKUST_NXT_DUAL` build target or
flashed artifact checksum. The recorded hardware identity and source pin
support the schema selection, while the physical board target remains
unconfirmed. The [December 14 diagnostic](hardware/CM5_ESC_GPS_UART_DIAGNOSTIC_2026-12-14.md)
could not read the connected firmware. Obtain `ver all`, artifact/build records
and board identification before claiming a match; a different vendor build
requires renewed schema validation. No controller firmware was flashed.

## Repository changes and preserved behavior

The H743 integration is `dc49539` merged by `f0dafd9`. Audit of its diff showed
that it added a separate `h743_v2_px4_1_18_passive` profile, contract, message
delta, build checks and extra telemetry. The original legacy contract and
transport example already existed. This rollback selects legacy by default
when calling `build.sh` with a firmware checkout and SHA, or `schema.py prepare`
without a profile. H743 and modern selections require explicit profile
arguments on deployment builds. An incorrect firmware pin fails before build.
Direct CMake builds of the pinned legacy and H743 profiles now check the
installed complete message set. Verification and activation require explicit
matching profiles, and runtime configuration cannot inherit a missing profile
from the invoking shell. The installer intentionally preserves an existing
operator configuration. Review and edit it before activating a rollback.

H743 documentation, message lock, full offline tests and conditional transport
provenance checks are retained for independent evaluation. Modern SITL remains
explicitly selected by the extended CI workflow and simulation tools. Direct
CMake development retains its historical modern default to support existing
SITL callers; deployment supplies the selected CMake profile explicitly. The
fast CI workflow now fetches the exact legacy firmware for schema regressions.

The branch starts at latest main in an isolated worktree. All committed changes
through that base are preserved. The original dirty `codex/pre-hardware-readiness`
checkout and other worktrees were left intact; their uncommitted changes have
no effect on this branch. No autonomy C++ implementation, safety thresholds,
throw admission, command ACK correlation, freshness handling, mission logic,
vision, recovery/activation code or simulator failure verdict was reverted.

## ROS 2 and DDS review

`schema.py` extracts from the exact Git commit and generates the local
`px4_msgs` compilation package. The legacy DDS contract requires publication of
five unversioned streams.

| Topic | Schema and behavior |
| --- | --- |
| `/fmu/out/vehicle_status` | `VehicleStatus`, arming state 2 for armed, active `nav_state`, source system/component and timestamp checked |
| `/fmu/out/vehicle_local_position` | `VehicleLocalPosition`, position and velocity validity flag checks |
| `/fmu/out/vehicle_odometry` | `VehicleOdometry`, timestamp and odometry/attitude validity handling |
| `/fmu/out/vehicle_gps_position` | `SensorGps`, integer latitude/longitude scaled by 1e7, fix type >=3 and range checks |
| `/fmu/out/failsafe_flags` | `FailsafeFlags`, legacy `primary_geofence_breached` and health/loss diagnostics |

The pinned firmware also publishes `/fmu/out/vehicle_attitude` and global
position; the normalized adapter uses odometry plus local position and GPS.
Battery, landed and command ACK publications are absent. Their unknown values
remain unavailable, so readiness and flight permissions remain blocked. The
vendor DDS subscription map contains `OffboardControlMode`, `TrajectorySetpoint`
and `VehicleCommand` input types. Their exact schemas are compiled, including
legacy `OffboardControlMode.actuator`, NED trajectory arrays and the legacy
8-bit command source component and ACK target component. The passive adapter
creates no command publisher or ACK subscription and refuses command requests.
An offboard or throw-launch attempt is outside the supported legacy profile.

The adapter requires source-newer PX4 timestamps, single publishers, expected
identity and monotonic expiry. Local position/odometry expire after 500 ms and
status/flags/GPS after two seconds. No freshness thresholds were changed.
Native PX4 clock translation and live DDS client behavior require bench proof.
The modern implementation retains its ACK/state correlation and authorization.

## UART, MAVLink and platform

Historical CM5-NANO-B Rev1.2 path was TELEM1/UART2 to CM5 UART0 `/dev/ttyAMA0`
(GPIO14/15, header 8/10) with LXD mapping `/dev/px4`, XRCE-DDS at 921600 baud.
USB-C to `/dev/ttyACM0` served host MAVLink router and QGroundControl over Wi-Fi.
TELEM2/UART4 was a deferred candidate for separate MAVLink at 115200 baud;
neither its pinmux nor the router migration was established. The December 14
guest inspection found no serial devices and inactive deployment units. Check
actual ownership, pinmux and baud on the host and inside the container. Do not
copy CM5 GPIO mappings onto CM4. Confirm CM4 carrier wiring, device tree, UART
alias/device and Jammy ARM64 support independently. CM5 uses a supported host
image with Jammy ARM64 system container unless native Jammy support is proven.

The repository does not own the host MAVLink router configuration. Read its
unit/config and preserve the known USB fallback. Use only one service per
physical serial path. The XRCE Agent settings belong in `/etc/drone/drone.env`.
The historical setting is `PX4_TRANSPORT=serial`, `PX4_SERIAL_DEVICE=/dev/px4`,
`PX4_BAUD_RATE=921600`, `ROS_DOMAIN_ID=42`, with the legacy profile. The example
leaves the device empty until selected. Verify domain, actual baud and port on
the controller. The vendor XRCE module defines `UXRCE_DDS_CFG` and
`UXRCE_DDS_DOM_ID`; it has no `UXRCE_DDS_PTCFG` definition. Never apply modern
parameter assumptions to an unconfirmed board.

## Regression results

Fresh checks were run with the exact vendor Git object using the existing
local `phase2b-local:runtime` ARM64 Jammy/Humble Docker image on macOS. No
hardware devices were passed through and container networking was disabled.

| Check | Result |
| --- | --- |
| Exact vendor lock and default CLI preparation | PASS — 184 schemas and DDS mapping |
| Linux deployment and profile unit tests | PASS — 42 passed, 4 skipped (H743 source, modern source, passive ROS and systemd integration prerequisites) |
| Offline simulation units | PASS — 36 passed, 1 skipped (PX4 source unavailable) |
| Shell syntax and default rejection checks | PASS |
| ROS 2 Humble/colcon build (all autonomy packages and vision) | PASS — five packages built, including firmware-derived `px4_msgs` |
| Installed schema verification / deployment build verification | PASS — `schema.py verify`, CMake exact message validation and `verify.sh build` with vision enabled |
| Legacy ROS telemetry / safety / mission / command-refusal regressions | PASS — colcon reports 103 tests, zero errors, failures or skips; includes legacy telemetry, safety policy, mission and throw coordination tests |
| Disconnected passive ROS launch | PASS — one launch regression, all command interlocks exercised without hardware |
| Live legacy firmware SITL | BLOCKED — no provisioned compatible PX4 simulator; passive profile has zero command authority |
| Modern live SITL and H743 live tests | NOT RUN — separate firmware/profile environments; no flight acceptance claimed |
| Target Pi systemd, real UART/DDS/MAVLink, controller identity | NOT RUN — requires hardware/target integration |

The ROS launch tests use synthetic DDS messages and mock command services.
Native modern command/ACK timing and legacy firmware wire transport remain
unverified in this run. Local logs are in `/private/tmp/nxtpx4-rollback-validation`
(`deployment-final.log`, `build.log`, `ros-tests.log`, `results.log`,
`passive.log`, `verify-build.log`, `simulation-unit.log`). The listed counts
represent this run only.

## Software deployment commands (controller disconnected)

On a prepared Pi Jammy ARM64 userspace, as the deployment operator, use a new
checkout so existing work and the active release remain intact. If using CM5
LXD, enter the supported Jammy guest first. Disconnect the controller and stop
any existing drone units before the passive rollout; verify services are stopped.

```bash
git clone --branch fix/restore-nxtpx4-legacy-compatibility https://github.com/hoangv77/drone_project.git ~/drone-nxtpx4-rollback
cd ~/drone-nxtpx4-rollback
# If installation is needed, follow deployment/cm5/README.md for Jammy setup.
bash deployment/cm5/install.sh
PX4_SOURCE=$HOME/nxtpx4-firmware-source
git init "$PX4_SOURCE"
PX4_COMMIT=4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c
git -C "$PX4_SOURCE" fetch --depth=1 https://github.com/Minderring/PX4-Autopilot.git "$PX4_COMMIT"
PROFILE=legacy_1_14_passive
bash deployment/cm5/build.sh "$PX4_SOURCE" "$PX4_COMMIT"
# Set RELEASE to the exact Verified release path printed by build.sh.
bash deployment/cm5/verify.sh build "$RELEASE" "$PROFILE" "$PX4_COMMIT"
```

Before activation, preserve a copy of the existing host environment and set the
profile in `/etc/drone/drone.env` explicitly using `sudoedit`. Keep the
controller disconnected and serial mapping absent or the device empty for the
initial check. The updater temporarily starts passive units to verify the new
release, then restores their prior running state. Run the following only on the
intended Pi with the controller disconnected and services disabled.

```bash
sudo systemctl stop drone-stack drone-agent
sudo systemctl disable drone-stack drone-agent
sudoedit /etc/drone/drone.env
# PX4_COMPATIBILITY_PROFILE=legacy_1_14_passive
bash deployment/cm5/update.sh --activate "$RELEASE"
# For a separate disconnected passive check, start the passive stack only.
sudo systemctl start drone-stack
bash deployment/cm5/verify.sh passive "$RELEASE" "$PROFILE"
sudo systemctl stop drone-stack drone-agent
```

Reuse the installer and verification commands in the primary deployment guide.
If vision/recording was enabled for the previous deployment, set
`DRONE_WITH_VISION=1` at install/build as appropriate. Activation validates a
matching compiled profile; older releases require matching environment settings
when intentionally restored. Never copy an H743 overlay into a legacy release.

## Read-only hardware verification and remaining blockers

1. Remove all propellers, isolate motor power as appropriate and establish a
   safe bench. Check flight-controller model, board revision and harness before
   energizing; resolve the reported battery/ESC power fault first.
2. With QGroundControl using the verified separate MAVLink link, record the
   output of `ver all`, `uxrce_dds_client status`, `mavlink status`, `gps status`,
   `param show UXRCE_DDS_CFG`, `param show UXRCE_DDS_DOM_ID`,
   `param show SER_TEL1_BAUD`, `param show SER_TEL2_BAUD` and the configured
   MAVLink instance parameters. Compare the actual artifact/source and board
   target with this report. Inspect parameters without writing them.
3. Check CM4/CM5 serial aliases, stable devices and service ownership with
   `ls -l /dev/serial/by-id /dev/ttyAMA* /dev/ttyACM*`, `udevadm info`,
   `sudo fuser -v /dev/ttyAMA0 /dev/ttyACM0` (replace paths with verified ones),
   `systemctl cat drone-mavlink-router` and `systemctl status serial-getty@ttyAMA0`.
   Inspect LXD device configuration if used. The Agent and MAVLink router must
   use independent ports. Do not change pinmux or physical parameters here.
4. After identity, transport and safety checks are satisfied, run only the
   verified legacy passive stack in the dedicated DDS domain; inspect logs and
   use `bash deployment/cm5/verify.sh hardware "$RELEASE" "$PROFILE"` from the
   prepared target. Verify five fresh streams, disarmed state, unknown battery
   and landing, absent command publishers and blocked flight permission.
5. Read-only ROS inspection in the new overlay uses the following commands.

```bash
source /opt/ros/humble/setup.bash
source "$RELEASE/install/local_setup.bash"
set -a; source /etc/drone/drone.env; set +a
export ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export FASTRTPS_DEFAULT_PROFILES_FILE=/etc/drone/fastdds.xml
ros2 topic list --no-daemon
ros2 topic info /fmu/out/vehicle_status --verbose
ros2 topic echo /drone/state --once
ros2 topic echo /drone/safety_status --once
ros2 topic echo /drone/mission_state --once
# Each discovered /fmu/in topic must have zero ROS publishers.
for topic in $(ros2 topic list | grep '^/fmu/in/'); do ros2 topic info "$topic"; done
```

Repeat safe telemetry observations with communication disconnected and restored;
verify stale data expires, health blocks and no arm permission is issued.
Stop passive units afterward. Hardware-only tests remaining include real client
and Agent timestamp mapping, GPS/attitude/odometry validity, actual parameter
and baud match, QGroundControl connection/recovery, host/container startup,
serial ownership, power and sensor health. Physical battery/landing data and
command ACK evidence cannot be obtained from the pinned DDS publication map.
The legacy profile cannot satisfy active flight requirements. Previous qualified
simulator work retains unresolved adverse recovery and armed FAULT behavior;
see [Phase 2C report](qa/phase2c/REPORT.md),
[release gates](qa/phase8_5/RELEASE_GATES.md) and the wiring reference. No
hardware flight acceptance is granted. Firmware flashing, motor output,
autonomous takeoff and throw launch remain outside this rollback.
