# Phase 7 CM5 passive deployment validation

**December 8, 2026 — FAIL.** The installed legacy release passed build verification. The deployment's configured DDS graph could not discover the live PX4 writers. Domain 0 with default transports discovered nine PX4 output writers, but none of the four tested streams delivered a sample. The required GPS writer was absent. Passive stack freshness and safety blocking were blocked because the stack was inactive.

The earlier [CM5 XRCE-DDS debugging report](cm5-xrce-debug.md) records December 4 evidence. Results below are from the December 8 campaign.

| Check | Result | Observed evidence |
| --- | --- | --- |
| Repository | PASS | main was clean at 2d56304 before and after the campaign. Local docs/cm5-xrce-debug remained at 3a91b1b. Reviewed deployment, compatibility, and safety documentation. |
| Runtime and resources | PASS | drone-ros2, Ubuntu 22.04.5 ARM64 under LXC, ROS 2 Humble. Four visible CPUs, 3.8 GiB available RAM, 18 GiB free disk, and 2 GiB /dev/shm. Host power, thermals, and contention were outside the container view. |
| Installed release | PASS | The ARM64 Agent executable was present. Required ROS executables and interfaces resolved from the installed overlay. Build verification exited 0 with 184 schemas matching legacy_1_14_passive and firmware commit 4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c. |
| Live firmware identity | BLOCKED | The release pin matches the supplied identity. Controller build identity, DDS parameter, and XRCE counters were not independently read. |
| Serial device and Agent | PASS | /dev/px4 was character device 204:64, root:dialout, mode 0660. drone-runtime belongs to dialout. Manual PID 554 ran MicroXRCEAgent serial -D /dev/px4 -b 921600 through the probes. |
| Agent session diagnostics | BLOCKED | /proc/554/fd returned Permission denied, sudo -n required a password, and the unit journal displayed no visible entries with a permissions warning. DDS writer discovery established entity visibility. Serial byte flow and live session counters remain unverified. |
| Deployed graph | FAIL | Domain 42 with either transport setup found no writers. Domain 0 with default transports found nine. Either localhost restriction independently hid those writers. |
| Four requested telemetry streams | FAIL | VehicleStatus, VehicleAttitude, SensorCombined, and VehicleLocalPosition each advertised one BEST_EFFORT / TRANSIENT_LOCAL writer. Each returned zero samples in 12 seconds with both BEST_EFFORT / VOLATILE and BEST_EFFORT / TRANSIENT_LOCAL subscriptions. |
| Legacy GPS | FAIL | /fmu/out/vehicle_gps_position had zero writers where the other nine were visible. The verified archive declares it as px4_msgs/msg/SensorGps. The interface cannot establish gps_fresh or gps_valid, and the required five-stream telemetry check cannot pass. |
| Activation and recovery | FAIL | Both units were disabled and inactive with MainPID=0. /opt/drone/current was absent and /opt/drone/state empty. Installed units matched the repository copies. The recovery helper requires an activation lock, journal, and matching release selection. |
| Passive stack | BLOCKED | No /drone/state, /drone/safety_status, or /drone/mission_state endpoint was visible. The release launch fixes read_only=true, sitl_commands=false, and monitor_only=true. Legacy battery and landing freshness should remain unavailable and permissions blocked. Live safety status and freshness were unverified. |
| QGroundControl | BLOCKED | No TCP 5760 listener was visible in the container. The reported Pi Wi-Fi endpoint was outside that namespace. No connection to it or MAVLink router action was taken. |

## Command evidence

```bash
git --no-optional-locks status --short --branch
git rev-parse --short docs/cm5-xrce-debug
RELEASE=/opt/drone/releases/a3a0ca8d5c89db4a47b08f0bfc1ab1adf0173945.JN8Thk7g
PYTHONDONTWRITEBYTECODE=1 timeout 35 bash deployment/cm5/verify.sh build \
  "$RELEASE" legacy_1_14_passive 4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c
systemctl show drone-agent drone-stack -p MainPID -p ActiveState -p SubState -p UnitFileState
ls -lL /dev/px4
id drone-runtime
ps -C MicroXRCEAgent -o pid,user,etime,stat,args
ls -l /proc/554/fd
journalctl --no-pager -u drone-agent -u drone-stack -n 15
ss -lntp '( sport = :5760 )'
```

Build verification printed **184 verified schemas** and **PASS verification completed**. Graph rows used independent daemon-free Humble rclpy processes with three seconds to discover endpoints. External file logging, ROS-out, and parameter services were disabled. Default transports used SKIP_DEFAULT_XML=1 with XML profile variables unset.

| Domain | ROS_LOCALHOST_ONLY | Transport profile | PX4 output writers |
| --- | --- | --- | --- |
| 42 | 1 | Deployed loopback UDPv4 XML | 0 |
| 42 | 0 | Default | 0 |
| 0 | 1 | Default | 0 |
| 0 | 0 | Deployed loopback UDPv4 XML | 0 |
| 0 | 1 | Deployed loopback UDPv4 XML | 0 |
| 0 | 0 | Default | 9 |

The nine /fmu/out/ writers were failsafe_flags, position_setpoint_triplet, sensor_combined, timesync_status, vehicle_attitude, vehicle_control_mode, vehicle_local_position, vehicle_odometry, and vehicle_status. The 13 visible /fmu/in/ endpoints each had one subscriber and zero publishers. The four tested writers identified as _CREATED_BY_BARE_DDS_APP_. The first sample invocation failed because its executor lacked the explicit ROS context. The corrected invocation exited successfully after 12 seconds with zero callbacks for each topic and durability.

## Confirmed causes and unresolved hypotheses

- Managed startup lacks the activation state and selection required by recovery. The manual Agent ran independently of the managed units.
- The deployed DDS domain and each ROS-side loopback restriction prevent discovery of the observed writers. The December 4 discovery pattern reproduced in independent processes.
- Writer discovery and compatible subscription QoS did not yield sample delivery. The remaining hypotheses include stalled PX4-to-Agent payload flow, DDS user-data delivery failure, or a live firmware wire-schema mismatch.
- The missing GPS writer is a live contract failure. The cause could be a controller build/export difference or incomplete XRCE entity creation. The verified release archive alone cannot resolve it.

## Prioritized next steps

1. While the existing Agent is running, collect read-only controller evidence in the existing PX4 MAVLink console using `ver all`, `param show UXRCE_DDS_DOM_ID`, and `uxrce_dds_client status`. Compare XRCE transmit counters across two readings while repeating bounded telemetry subscriptions. Have an authorized operator inspect the Agent serial descriptor, existing terminal output, and unit journals.
2. Compare the live controller build and export map with the archived release, including GPS. Resolve sample delivery and confirm matching domain and transport before requesting approval for persistent DDS configuration changes.
3. After serial ownership, telemetry, and DDS configuration are resolved, request operator approval for `bash deployment/cm5/update.sh --activate "$RELEASE"`. This changes the release selection and cycles the managed services. The operator must separately approve releasing the manual Agent first. The updater preserves service enablement and restores the initially inactive units after verification. Request separate approval for `sudo systemctl start drone-stack` to inspect the three passive outputs, freshness, and blocked safety permissions.

The campaign created or edited no files, changed no services or configuration, published no /fmu/in/ messages, and delivered no command service requests or flight commands. Cold boot, reconnect, and rollback tests were skipped because they change runtime state. Physical flight and throw-launch remain prohibited.
