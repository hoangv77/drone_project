# CM5 ESC, GPS and UART diagnostic · 2026-12-14

**Overall verdict: NOT FLIGHT CLEARED.** The inspection ran inside the CM5's
`drone-ros2` LXD guest. The shared kernel shows CM5 UART2 and UART4 disabled,
the guest exposes no PX4 serial endpoint, and neither drone service is active.
ROS discovery returned no vehicle publishers. The session could establish
neither live physical telemetry nor the controller's current arm state.

| Category | Result | Evidence |
| --- | --- | --- |
| Environment baseline | PASS | LXD guest, CM5 model, checkout and installed ROS underlay identified. |
| Host boot settings, serial ownership and LXD passthrough | BLOCKED | Host boot files absent in guest. LXD socket denied access even outside the command sandbox. Guest cannot resolve host owners. |
| UART mapping and harness | PARTIAL | Shared-kernel UART inventory verified. Installed harness and controller connector unverified. |
| UART MAVLink | BLOCKED | UART2/UART4 disabled, guest endpoint absent, host ownership and PX4 instance/baud unknown. No serial sample. |
| GPS detection | BLOCKED (UNKNOWN) | Installed port and module identity unverified. No fresh GPS-driver or raw GPS evidence. |
| GPS fix | BLOCKED (UNKNOWN) | No sample carrying fix quality, satellites or source time. |
| GPS estimator acceptance and position validity | BLOCKED | No live local/global estimator status. |
| ESC wiring and configuration | PARTIAL | Manufacturer specifications identified for the reported model. Harness, active output assignments and protocol unverified. |
| ESC powered functionality | BLOCKED | ESC rail and telemetry unavailable. Motor testing requires separate human authorization and supervision. |
| CM5 to PX4 telemetry transport | PARTIAL | Guest configured for serial XRCE-DDS via `/dev/px4`; no live transport identified. |
| ROS 2 telemetry | BLOCKED | Discovery worked but only returned `/parameter_events` and `/rosout`. |
| Battery and power | BLOCKED | No battery samples, ESC rail measurement or motor-power evidence. |
| Safety | BLOCKED | No fresh hardware arm-state evidence or physical view of the bench. Kernel warning access denied. |

## Baseline

- Started at `2026-12-14T20:21:59+00:00` as `drone` (UID 1001) on
  `drone-ros2`. Ubuntu 22.04.5 LTS, aarch64, ROS 2 Humble installed at
  `/opt/ros/humble`. `/run/systemd/container` returned `lxc`. The shared
  device tree identifies Raspberry Pi Compute Module 5 Rev 1.0.
- Checkout `/home/drone/ros2_ws/src/drone_project`, `main...origin/main`,
  commit `2d563045a136a0433f8ad4944f221905f001fabb`. Two pre-existing untracked
  notes were present, `docs/qa/cm5-telem2-uart.md` and
  `docs/qa/cm5-xrce-debug.md`. Recent history included the throw-launch guard
  changes and the agent testing guide. The guest's deployment pointer resolves
  to release `bacee141c4859fc510e360e357de509b64a833cf`, separate from checkout HEAD.
- Earlier records identify an HKUST UAV NxtPX4 and report custom HKUST_NXT_DUAL
  PX4 1.14.3. The guest selects `legacy_1_14_passive`, whose schema contract
  pins vendor source `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c`. The running
  controller's identity, board revision and firmware could not be read.
  [CM5 compatibility contract](../../deployment/cm5/COMPATIBILITY.md)
- Guest `drone-agent` and `drone-stack` are disabled and inactive with
  `MainPID=0`. No Agent, PX4, MAVLink bridge, ROS stack or simulator process
  was visible in the guest process inventory. Host processes are outside that view.

## UART and transport

| Shared-kernel alias | Device tree node | Status | Kernel tty |
| --- | --- | --- | --- |
| serial0 / uart0 | RP1 serial@30000 | okay | ttyAMA0 (204:64) |
| serial1 / uart1 | RP1 serial@34000 | disabled | None observed |
| serial2 / uart2 | RP1 serial@38000 | disabled | None observed |
| serial3 / uart3 | RP1 serial@3c000 | disabled | None observed |
| serial4 / uart4 | RP1 serial@40000 | disabled | None observed |
| serial10 / uart10 | SoC serial@7d001000 | okay | ttyAMA10 (204:74) |

The Bluetooth alias points to the Bluetooth child of SoC `serial@7d50c000`.
Device-tree stdout is `serial10:115200n8` and the kernel command line lists
`console=tty1`. Neither establishes host serial-getty ownership. The guest
has a console getty and no active serial-getty unit. Guest `/dev/px4`,
`/dev/ttyAMA*`, `/dev/ttyACM*`, `/dev/ttyUSB*` and `/dev/serial*` were
absent. The guest account lacks `dialout` membership, and the guest group
lists `drone-runtime`. Actual device permissions could not be checked.
Host boot overrides, getty state, device ownership and LXD mappings remain
unknown.

The untracked UART note documents a **candidate** RP1 UART4 to PX4 TELEM2
harness. The NxtPX4v2 manual maps its TELEM1 to its own UART2 and TELEM2 to
its own UART4. The numbering belongs to two different boards. Installed
connector labels, revisions, signal levels and TX-to-RX/RX-to-TX/common-ground
continuity require a physical check. [NxtPX4v2 manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual)

The guest configuration contains `PX4_TRANSPORT=serial`,
`PX4_SERIAL_DEVICE=/dev/px4`, `PX4_BAUD_RATE=921600` and `ROS_DOMAIN_ID=0`.
Earlier project records describe USB XRCE on `/dev/ttyACM0`. The untracked
December 4 XRCE note instead records `/dev/px4` with device number 204:64
and historical domain-0 endpoints. The current sysfs mapping of 204:64 is
`ttyAMA0`. The configured baud is for the XRCE Agent. MAVLink and Micro
XRCE-DDS use distinct wire protocols. No current PX4 MAVLink instance, port,
mode, or baud was established from a controller export or accessible log.

Serial capture was skipped because no guest endpoint was present and host
ownership and line settings were unverified. Frame CRCs, message counts,
heartbeat receipt times and system/component IDs are unavailable. A future
RX-only capture must correlate successive valid frames and receive times to
the independently identified physical sender and rule out simulation and
replay. RX heartbeat evidence establishes only one direction. Bidirectional
verification is **NOT TESTED** and requires separate authorization. Preserve
the existing USB arrangement pending host verification and any approved changes.

## GPS and estimator

The actual module, connector and GPS UART are unknown. For confirmed
NxtPX4v2 hardware the manufacturer documents GPS1 on flight-controller UART1
and notes peripheral power outputs can be unavailable under USB-only power.
This is a possible bench limitation, and no power state or wiring change was
used to test it. [NxtPX4v2 manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual)

No `GPS_RAW_INT`, `GPS2_RAW`, `GLOBAL_POSITION_INT`, or ROS
`/fmu/out/vehicle_gps_position` samples were accessible. Satellite count,
fix type, HDOP/VDOP, coordinate presence and timestamps are all unknown. No
exact coordinates were collected. A fresh driver/raw stream can establish
detection even indoors without a usable fix. A usable fix requires fresh
quality evidence. Estimator fusion and valid position require separate
estimator evidence. Cached positions and SITL samples cannot qualify any
physical GPS result.

## ESC and power

The reported MicoAir Bluejay-4IN1-33A is listed with Bluejay firmware,
DShot300/600 and 2–6S LiPo input. These are product specifications. The
general Bluejay wiring manual provides connector diagrams for other ratings,
so the installed 33A revision and harness need their own pinout confirmation.
[MicoAir ESC specifications](https://micoair.com/esc/)
[MicoAir Bluejay wiring manual](https://micoair.com/en/docs/esc/esc)

No available parameter export or live status established the active actuator
mapping, output group, DShot mode, motor assignments or ESC telemetry.
No PX4 battery status was received. The FC's sensed battery voltage, voltage
measured at the ESC supply rails, and power delivered to the motors are
independent observations. ESC power and motor behavior remain unverified.
The legacy DDS profile can lack battery and landing telemetry, so absence
from ROS alone cannot identify a power fault.

## ROS 2 observations

Daemon-free discovery used the installed Humble underlay with bounded
observation windows. Domain 0 with the deployed localhost XML, domain 0
with default transports, and an additional domain-42 localhost comparison
all showed only `/parameter_events [rcl_interfaces/msg/ParameterEvent]` and
`/rosout [rcl_interfaces/msg/Log]`. Node probes on domain 42 with the local
profile and domain 0 with default transports listed no nodes. There were
no `/fmu` or `/drone` endpoints for GPS, vehicle status, estimator,
battery, health or safety. No endpoint existed to sample freshness or
attribute to a physical controller. Live heartbeat, battery, arm state,
GPS and estimator evidence all remain unavailable.

## Read-only checks and limits

| Commands used | Sanitized result |
| --- | --- |
| `date -Is`, `hostname`, `id`, `pwd`, `git status --short --branch`, `git rev-parse HEAD`, `git log -5 --oneline`, `git remote -v` | Baseline recorded above. |
| `lxc list`, `lxc config show drone-ros2` | Snap runtime directory write blocked in sandbox. Read-only retry outside sandbox reached a Unix socket permission denial. |
| `systemctl status drone-agent drone-stack --no-pager`, `systemctl show`, `systemctl list-units '*getty*' --all`, `systemctl list-unit-files 'serial-getty*'`, `ps -eo pid,comm` | Guest service and process inventory only. |
| `ls -l /dev/ttyAMA* /dev/ttyACM* /dev/ttyUSB* /dev/serial* /dev/px4`, `fuser -v /dev/px4 /dev/ttyAMA0 /dev/ttyAMA10 /dev/ttyACM0`, `getent group dialout lxd` | Guest paths absent and ownership indeterminate. No tty opened. |
| Read `/proc/device-tree/aliases`, alias targets and status, `/sys/class/tty/ttyAMA*/dev`, console settings and guest boot path | UART mapping above. Host boot file inaccessible from guest. |
| `dmesg --level=warn,err,crit,alert,emerg`, `journalctl -k`, service journal queries | Kernel buffer denied and no journal entries visible to this account. |
| Filtered `/etc/drone/drone.env`, inspected deployment pointer and searched accessible project/release paths for PX4 captures and exports | Deployment settings recorded above. No relevant live post-install export/capture found. |
| `timeout 8 ros2 topic list -t --no-daemon --spin-time 3`, `timeout 8 ros2 node list --no-daemon --spin-time 3` | Process-local ROS environment only. No vehicle endpoints or samples. |

No vehicle commands, serial opens, service changes, power actions or physical
tests were performed. There was no observable trigger for the stop rule.
Arm state and electrical, thermal and actuator conditions remained outside
the available evidence. No build or SITL run was needed for this report.

## Human-supervised follow-up

1. Start with a host-console inspection and a propeller-free, unpowered
   wiring review. Read host boot settings, actual serial device names,
   kernel warnings, getty and serial ownership, and expanded LXD device
   mappings. Photograph module and carrier labels and trace the UART, GPS
   and ESC harnesses against the exact revisions. Keep the existing USB path.
2. Review an existing controller parameter export or authorized bench
   evidence for port assignments, MAVLink instance/baud, GPS binding and
   actuator functions. Any service restart, ownership or settings change,
   active communication or power action requires a separate supervised
   session. For a later passive capture, require a verified unowned device
   and existing correct settings. Record CRC-valid message counts, receipt
   times and sender IDs. Check GPS indoors for detection and with sky view
   for fix quality if the bench supervisor approves. Record coordinate
   presence only. Verify separate estimator validity and live arm state.
3. Before a separately authorized propeller-free motor test, require positive
   live disarmed confirmation, inspected harness and polarity, verified
   compatible power and ESC rail, correct output assignments and signal
   protocol, a secured bench, and a supervisor with a safe power cutoff.
   Stop for unexpected arm state, heating, electrical warnings or motion.
4. Before any physical throw-launch test, the project requires separate
   physical release approval and closure of the project safety and
   simulation acceptance gates, including qualified source timing and the
   recovery envelope. Bench observations cannot supply those gates. The
   current physical compatibility profile is telemetry-only.
   [Safety constraints](../agent/SAFETY_CONSTRAINTS.md)
   [Release gates](../qa/phase8_5/RELEASE_GATES.md)
