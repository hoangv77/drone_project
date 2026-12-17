# CORVON H743 V2 and CM5 UART diagnostics

17 December 2026 · Ubuntu 24.04.5 aarch64 · CM5 Rev 1.0

**UART2 / TELEM2 DDS — FAIL at host configuration.** RP1 UART2 is
disabled. ttyAMA0 is UART0. Physical continuity and DDS traffic remain unknown.

**UART4 / TELEM1 MAVLink — BLOCKED, communication unverified.** Kernel
mapping confirmed. No current device access, confirmed FC settings or bench
clearance. Neither result establishes a faulty FC or cable.

**Power first.** Repeated kernel undervoltage events occurred during inspection.
No hardware serial port was opened, no PING was transmitted on hardware, no
services were started or changed, and no boot, LXD or firmware changes were made.
Motor isolation was not independently verified.

## Host evidence and reproducible checks

Commands below summarize the inspection. Paths under /proc/device-tree
describe the booted system. Header numbers are standard 40-pin equivalents,
not CM5 module contacts, carrier test pad numbers or FC connector positions.

| RP1/SoC alias | DT node suffix and state | Linux sysfs, major:minor | TX / RX GPIO | Header TX / RX |
|---|---|---|---|---|
| serial0 = uart0 | RP1 serial@30000 okay | ttyAMA0 204:64 | 14 / 15 | 8 / 10 |
| serial2 = uart2 | RP1 serial@38000 disabled | absent | 4 / 5 candidate only | 7 / 29 |
| serial4 = uart4 | RP1 serial@40000 okay | ttyAMA4 204:68 | 12 / 13 | 32 / 33 |
| serial10 = uart10 | SoC serial@7d001000 okay | ttyAMA10 204:74 | debug, excluded | — |

- Read model, uname -m, /etc/os-release and /proc/cmdline. Console tty1.
  grep -vE '^#|^$' /boot/firmware/config.txt showed enable_uart=1 and
  dtoverlay=uart4-pi5 under all, no UART2 overlay. dtoverlay -l warned
  "no matching platform found" and listed none. The active tree takes precedence.
- Read /proc/device-tree/aliases/{serial,uart}* and each target's status.
  Python pathlib indexed phandle files and resolved pinctrl-0 for UART0 and
  UART4 to rp1_uart0_14_15 and rp1_uart4_12_13. Read pin_txd/pins and
  pin_rxd/pins in those and rp1_uart2_4_5 under
  /proc/device-tree/axi/pcie@120000/rp1/gpio@d0000. UART2 has a defined
  group without an active assignment. No CTS/RTS groups selected. Installed
  /boot/firmware/overlays/README confirms uart2-pi5, optional CTS/RTS 6/7,
  and uart4-pi5 optional CTS/RTS 14/15 (would conflict with UART0).
  pinctrl unavailable and /sys/kernel/debug/pinctrl denied. Register state
  and routing to the actual connector remain unverified.
- realpath /sys/class/tty/ttyAMA*/device/of_node and cat of each dev and
  console attribute gave the mappings above and N for all consoles.
  journalctl -k -b -g 'voltage|power supply|ttyAMA' confirmed PL011
  at 1f00030000, 1f00040000 and 107d001000. December 14 guest report
  had UART4 disabled. That observation is obsolete for this boot.
- ls /dev/ttyAMA* and fuser -v /dev/ttyAMA{0,2,4} found no accessible
  paths in this restricted session. /proc/tty/driver/ttyAMA denied.
  Host /etc/group lists drone in dialout but id here lacks dialout.
  Node permissions and open owners unknown. systemctl list-units 'serial*'
  failed to connect to bus. Only getty@tty1 visible in /run/systemd/units,
  no matching serial wants links. No demonstrated serial-getty conflict.
  /etc/systemd/system/drone-mavlink-router.service targets USB ttyACM0
  at 2000000. Runtime and additional endpoints unverified.
- journalctl -k -b -g Undervoltage showed "Undervoltage detected!" at
  17:07:12, 17:09:25, 17:09:35, 17:09:41 and repeatedly through at least
  17:11:05 host time. Read rpi_volt /sys/class/hwmon/hwmon2/in0_lcrit_alarm
  as 1, then 0, then 1. vcgencmd get_throttled lacked /dev/vcio.
  These events substantiate a power integrity problem beyond the reported
  supply capability warning. Causality for earlier silence is unknown.

## LXD and DDS

lxc config show drone-ros2 --expanded failed creating the snap runtime
directory on a read-only mount. Direct curl via the LXD unix.socket failed
with EPERM. Guest rootfs permission denied. Current expanded devices, env,
unit overrides, process ownership, Agent executable and libraries could not
be independently read. No inference of missing host nodes or stopped services
from sandbox visibility.

Operator's last successful mapping was host /dev/ttyAMA0 to guest /dev/px4.
That selects GPIO14/15 if unchanged. It cannot serve GPIO4/5. December 14
guest report (local retest-1214/live, 425f4e1, docs/hardware/CM5_ESC_GPS_UART_DIAGNOSTIC_2026-12-14.md)
recorded /dev/px4 absent then, PX4_SERIAL_DEVICE=/dev/px4,
PX4_BAUD_RATE=921600, ROS_DOMAIN_ID=0, inactive disabled drone-agent and
drone-stack, release bacee141. These are different snapshots.
Main deployment/cm5/systemd/drone-{agent,stack}.service read
/etc/drone/drone.env and invoke recovery/activation.py boot then launch
agent or stack. Prior entity creation on another FC proves no current link.

**Firmware compatibility issue.** Reported legacy_1_14_passive targets vendor
1.14.3 (local git describe in ~/px4-firmware-source returned
v1.14.3-5-g4a0e65f233). Its schema contract cannot validate this 1.18.0
deployment. That does not prevent raw reception. Main and
feature/h743-cm5-deployment had identical COMPATIBILITY.md at inspection.
The [proposed H743 profile](https://github.com/hoangv77/drone_project/blob/feature/h743-px4-compatibility/deployment/cm5/COMPATIBILITY.md)
identifies Agent v2.4.2 as suitable with verified provenance, Humble,
Fast DDS 2.6.x and Fast CDR 1.x resolved from /opt/ros/humble/lib.
Reported Agent version agrees. Installed compatibility remains unverified.

Verify actual target corvon_743v2_default, board ID 1229 and firmware
935addf1d6bec6e955b155494a52e7eb4b750eb3 before adopting the proposed
h743_v2_px4_1_18_passive profile in a separate reviewed release. Match
px4_msgs df266a085bee25557883dd387efcaee2d837f39c, generated uORB schemas,
dds_topics.yaml, versioned status, position and battery topics, GPS,
geofence and landing fields. Validate the contract including ACK schema
without enabling command endpoints. Preserve old release. No relabeling,
fabricated manifest, generic SITL substitution or firmware flash.

[Upstream board](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/boards/corvon/743v2/default.px4board)
assigns TEL1 to FC /dev/ttyS0 and TEL2 to FC /dev/ttyS3. Confirm installed
build. [XRCE client](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/src/modules/uxrce_dds_client/uxrce_dds_client.cpp)
sets CRTSCTS when UXRCE_DDS_FLCTRL > 0.
[MAVLink config](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/src/modules/mavlink/module.yaml)
defines 0 off, 1 on, 2 auto. Three-wire harnesses cannot supply CTS.
Verify both ends, including Agent invocation and live termios if available.
No confirmed FC configuration defect.

## Serial evidence

| Source / device | Baud | Duration | RX total | Errors | Owner |
|---|---:|---|---|---|---|
| Earlier ttyAMA0 | 921600 | unknown | 0 B | unreported | none reported by earlier fuser |
| Earlier ttyAMA4 | 57600 | unknown | 0 B | unreported | none reported by earlier fuser |
| Current UART2 | 921600 intended | not run | unknown | no kernel tty | N/A |
| Current ttyAMA0 | 921600 historical | not run | unknown | namespace inaccessible | unknown |
| Current ttyAMA4 | 921600 intended | not run | unknown | namespace inaccessible | unknown |

Earlier heartbeat failed at 57600. No present sample, valid frames,
heartbeat result, response count or RTT available. Hardware requests sent
0 of 5. No inference about 921600 from 57600. Raw bytes alone cannot
validate either protocol. No passive DDS data would also be inconclusive
without confirming client state and session initiation.

Adapted ~/retest-1214/observe.py for one 10 s observation with optional
MAVLink decoding, restoring termios. Ran ~/mavlink-test/bin/python
h743_uart.py --help and a local mocked I/O test (test.py, pymavlink
2.4.50). Synthetic PX4 heartbeat 1/1, five outbound PING frames checked
for type and zero targets, wrong sequence injected for each, four correct
echoes accepted and missing sequence 3 timed out under simulated select.
No hardware evidence. [PX4 PING handler](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/src/modules/mavlink/mavlink_receiver.cpp)
returns request sequence and timestamp addressed to sender.

## Prioritized recovery and remaining operator work

1. **Power integrity, confirmed.** Keep motors physically disconnected.
   With power removed verify separate appropriate supplies, cable and connector
   ratings, polarity, common ground and no inter-board VCC tie or USB backfeed.
   Check CM5 input and FC rail against carrier and FC specifications under
   normal bench load. Require stable readings and no new undervoltage events.
2. **Suspected wiring mismatch, insufficient physical evidence.** Confirm
   carrier revision and pin 1 orientation against schematics. Main
   docs/DRONE_WIRING_REFERENCE.md describes older NxtPX4 TELEM1 DDS
   on CM5 UART0. Do not transfer its FC pinout. With all supplies and USB
   removed, meter continuity and shorts, verify 3.3 V logic compatibility
   and connector orientation. Trace TELEM2 RX to GPIO4 and TX to GPIO5
   (or document actual GPIO14/15), TELEM1 RX to GPIO12 and TX to GPIO13,
   and both grounds. Check crimps, pad joints and swapped cables.
   Once stable, compare idle level and transitions at each FC TX and
   corresponding CM5 RX using a high impedance analyzer, then the reverse
   path only during authorized PING. At 921600 expect about 1.085 µs/bit.
3. **FC configuration, insufficient evidence.** Via separate USB QGC MAVLink
   Console run only these read-only queries. Record exact output, including
   missing parameters, and compare active device, baud and flow with saved
   settings. Require one MAV instance on TELEM1 and XRCE on TELEM2 with no
   competing assignment. Check IDs and domain. Do not change parameters.

```sh
ver all
mavlink status
uxrce_dds_client status
param show MAV_SYS_ID
param show MAV_COMP_ID
param show MAV_*_CONFIG
param show MAV_*_MODE
param show MAV_*_RATE
param show MAV_*_FLOW_CTRL
param show SER_TEL1_BAUD
param show SER_TEL2_BAUD
param show UXRCE_DDS_CFG
param show UXRCE_DDS_FLCTRL
param show UXRCE_DDS_DOM_ID
```

4. **CM5 configuration, confirmed UART2 disabled.** If tracing proves GPIO4/5,
   propose dtoverlay=uart2-pi5 after checking pin conflicts. Obtain operator
   approval before edits and schedule any reboot separately. Recheck the
   live mapping before proposing approved LXD passthrough of that actual
   node to /dev/px4 with correct guest group access. If GPIO14/15 is wired,
   document UART0 and decide whether to retain it or physically move to UART2.
   No UART4 overlay change indicated.
5. **Native host checks still required.** Run outside the restricted session.
   Verify guest device major/minor against host and inspect actual Agent
   prefix, agent-build.json, version metadata and linked libraries. Do not
   stop owners or start services. Resolve conflicts only after approval.

```sh
pinctrl get 4-5
pinctrl get 12-15
ls -l /dev/ttyAMA*
sudo fuser -v /dev/ttyAMA*
systemctl list-units --all 'serial-getty*' drone-mavlink-router.service
lxc config show drone-ros2 --expanded
lxc exec drone-ros2 -- sh -c '
ls -l /dev/px4
systemctl cat drone-agent drone-stack
systemctl is-active drone-agent drone-stack
grep -E "^(PX4_|ROS_DOMAIN_ID|.*PROFILE|.*AGENT_PATH)" /etc/drone/drone.env
find /opt /usr/local -name MicroXRCEAgent -o -name agent-build.json
dpkg-query -W ros-humble-fastrtps ros-humble-fastcdr
'
# In guest, set AGENT to verified installed executable path
ldd "$AGENT" | grep -Ei 'fastdds|fastrtps|fastcdr|not found'
```

6. **Supervised retest only.** Verify motors disconnected, stable power,
   unowned ports including guest, isolated direct link without forwarding,
   unused sender 245/191, 8N1 and no required handshaking. Use examples only
   after confirming both rates and device paths. Record ownership immediately
   before each run. Skip if any owner or uncertainty. Listen counts raw and
   parsed traffic together. Exclude BAD_DATA and UNKNOWN from valid messages.

```sh
~/mavlink-test/bin/python h743_uart.py /dev/ttyAMA2 921600 raw --bench-verified
~/mavlink-test/bin/python h743_uart.py /dev/ttyAMA4 921600 listen --bench-verified
# Only after identifying the expected PX4 heartbeat
~/mavlink-test/bin/python h743_uart.py /dev/ttyAMA4 921600 ping --bench-verified
```

PING mode rechecks heartbeat then sends five requests, one second maximum
receive window each. Match source system/component, return target, sequence
and timestamp. Report monotonic RTT per match and loss separately. Upgrade
MAVLink from unverified to raw only, valid MAVLink or bidirectional per
evidence. Verify DDS separately with approved compatible Agent session and
fresh expected telemetry before claiming a DDS pass. No autonomy startup.
