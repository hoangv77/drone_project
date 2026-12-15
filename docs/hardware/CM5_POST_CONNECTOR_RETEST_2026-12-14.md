# CM5 post-connector communication retest · 2026-12-14

**All three live tests BLOCKED.** The CM5 kernel still registers both UARTs. No post-replacement serial sample, ROS telemetry or QGroundControl log was available. Connector effectiveness is undetermined. This is a communications record only.

## Before and after

| Subsystem | Previous result | With replacement connectors | Evidence this session | Verdict | Remaining blocker | Next diagnostic |
|---|---|---|---|---|---|---|
| MAVLink on TELEM2 | Two passive rounds, 0 bytes and 0 heartbeats despite reported PX4 TX about 13,200 B/s at 921600 | No capture | UART4 enabled, 204:68 registered | BLOCKED | Native device, ownership and safety gates unverified | Obtain a supervised native receive-only sample |
| XRCE-DDS on TELEM1 | Passthrough reported verified, interactive permissions insufficient, agent inactive, physical traffic unproven | No fresh PX4 samples observed through an authorized session | UART0 registered at 204:64, LXD inaccessible | BLOCKED | Guest state and runtime access unknown | Check guest mapping, account, agent and source before subscribing |
| GPS1 on PX4 UART1 | Operator reported UBX at 115200, about 1237 B/s and 8 Hz, fix 0, 0 satellites used | Driver and positioning unknown | No live data path or new console output | BLOCKED | Fresh controller evidence absent | Collect redacted QGC evidence below |

## Read-only observations

Local date Dec 14 in Chicago. UTC clock sample Dec 15 at 00:47:56. This is an environment timestamp only.

```text
uname -m                           aarch64
cat /proc/device-tree/model        Raspberry Pi Compute Module 5 Rev 1.0
ps -p 1                            codex
grep -E 'uart[04]|enable_uart' /boot/firmware/config.txt
enable_uart=1
dtoverlay=uart4-pi5
cat /proc/device-tree/aliases/serial4
/axi/pcie@120000/rp1/serial@40000
cat /proc/device-tree/axi/pcie@120000/rp1/serial@40000/status
okay
cat /sys/class/tty/ttyAMA{0,4}/dev
204:64
204:68
ls -l /dev/ttyAMA{0,4} /dev/px4   No such file or directory (sandbox)
timeout 3 fuser /dev/ttyAMA4       Specified filename /dev/ttyAMA4 does not exist
cat /proc/tty/driver/AMBA          Permission denied
systemctl is-active drone-stack drone-agent
Failed to connect to bus: Operation not permitted
timeout 5 lxc list drone-ros2      snap.lxd runtime directory read-only
```

The LXD socket exists. A bounded read-only instance query failed with Operation not permitted. The sandbox process list cannot establish host or guest inactivity. The host drone-mavlink-router unit file references ttyACM0. Its runtime state and other owners remain unknown. Absence of /dev/px4 here says nothing about the guest.

UART4 boot settings and alias agree with the later investigations. GPIO12/13 mux and PX4 settings are prior evidence. No repeat pin audit. Raw bytes, valid frames, valid heartbeats, sender IDs, receive timestamps, arm state and serial error deltas are **unmeasured**. No comparison with zero can establish improvement or persistent failure.

## Roadmap and release gates

1. **Bench clearance pending.** Require operator confirmation of safe electrical connections, removed propellers, secured aircraft and disarmed PX4. Verify autonomy inactive on host and guest and obtain explicit powered capture approval. No serial opens, router or service starts, flight commands, parameter or firmware changes occurred.
2. **UART4 reception pending.** On native CM5 verify exclusive availability and current physical TELEM2 source. Collect a bounded 10 s receive-only 921600 sample with the fields above. Require repeated valid frames correlated with physical PX4 and exclude simulation or forwarding. Bytes without valid frames are PARTIAL. Only verified prerequisites and zero bytes justify FAIL. If silence persists, prioritize a power-off inspection of connector orientation, seated contacts, common ground and end-to-end continuity on the documented TELEM2 TX to GPIO13 RX path. Have the operator verify board revisions and manuals before probing. Localize any signal loss between source and receiver before revisiting software.
3. **ROS transport pending.** Verify host ttyAMA0 to drone-ros2 /dev/px4 mapping, guest device permissions and effective drone-runtime groups. Check drone-agent and drone-stack status, process arguments, agent executable and shared libraries. Confirm 921600, domain 0 and matching legacy_1_14_passive build and runtime schemas for physical PX4 1.14.3. These are expected settings. Current deployment is unverified. Prior interactive permissions and inactive agent are software leads only. If inactive, obtain separate operator authorization before any agent action. For an already authorized session, correlate the serial owner and PX4 client with increasing source timestamps and repeated fresh vehicle status samples on /fmu/out/vehicle_status. Exclude simulators and replay. Topic discovery alone is insufficient.
4. **GPS communication and navigation pending separately.** Request timestamped QGroundControl PX4 console output from the physical controller. Use `gps status`, a short `uorb top` sample and successive `listener sensor_gps` samples for driver, rates, advancing timestamps, satellites used, fix, eph and epv. Request `ekf2 status`, `listener estimator_status_flags`, `listener vehicle_local_position` and `listener vehicle_global_position` for active estimator GPS fusion, horizontal and vertical validity, global reference and freshness. Use `listener sensor_mag` for magnetometer detection and device ID. Redact all coordinates including reference and home coordinates before sharing. All these live fields remain unknown. Prior GPS traffic established neither a fix nor fusion.

No new software fault or physical defect was established. Device visibility is an execution constraint. Electrical continuity remains the leading unresolved UART4 question.

## Sources and publication

Reviewed main at ab99c44 including AGENTS.md, [wiring](../DRONE_WIRING_REFERENCE.md), [UART QA](../qa/cm5-telem2-uart.md), [earlier diagnostic](CM5_ESC_GPS_UART_DIAGNOSTIC_2026-12-14.md), [safety](../agent/SAFETY_CONSTRAINTS.md) and [compatibility](../../deployment/cm5/COMPATIBILITY.md). Later UART findings on diagnostics/cm5-uart4-20261214 (50c6713, CM5_UART4_ROOT_CAUSE_REPORT_2026-12-14.md) and docs/cm5-uart4-investigation-20261214 (55f7cff) supersede the older disabled UART4 observation. Numeric GPS baseline and prior passthrough confirmation come from the operator brief.

Shell git fetch could not resolve github.com. GitHub connector reads supplied the three published tips. A separate local worktree used a selected-file snapshot for drafting. The publication base is the actual main commit. Only this report belongs in the remote change.
