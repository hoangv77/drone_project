# CM5 PX4 XRCE-DDS telemetry diagnostics

Diagnostics ran on December 4, 2026 in the Ubuntu 22.04 ARM64 LXD container
`drone-ros2` with ROS 2 Humble, Agent v2.4.2, and repository commit `a3a0ca8`.
The controller was reported to run custom HKUST_NXT_DUAL PX4 v1.14.3. Its
console was reported to show the XRCE client connected at approximately
48 KB/s outgoing payload.

## Findings

**The live PX4 DDS endpoints were discovered on domain 0. The deployment
configures ROS domain 42.** This establishes a mismatch at discovery.
Both ROS-side loopback restrictions independently hid the domain-0 endpoints.
Restoring topic visibility required a domain-0 probe with default transports.
Telemetry samples were still unverified after discovery succeeded.

PX4 v1.14.3 sends `UXRCE_DDS_DOM_ID` in its XRCE participant creation request.
The pinned vendor source defaults it to 0. In the local Agent source,
`XRCE_DOMAIN_ID_OVERRIDE` applies only when the XRCE client requests domain
255. The Agent process's `ROS_DOMAIN_ID` does not override a domain-0 request.
The controller's current parameter value was not read during this session.
[PX4 participant creation](https://raw.githubusercontent.com/PX4/PX4-Autopilot/v1.14.3/src/modules/uxrce_dds_client/uxrce_dds_client.cpp) · [Pinned vendor parameter definitions](https://raw.githubusercontent.com/Minderring/PX4-Autopilot/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/src/modules/uxrce_dds_client/module.yaml)

## Agent and deployment inspection

Read-only commands used for process, device, network, and deployment inspection:

```bash
hostname
uname -m
git rev-parse --short HEAD
ps -p 448 -o user:20,pid,ppid,unit,args
ls -l /dev/px4
readlink /proc/448/ns/net /proc/self/ns/net
tr '\0' '\n' </proc/448/environ | rg '^(ROS_|RMW_|FASTRTPS_|FASTDDS_)'
ss -uanp
journalctl _PID=448 -n 35 --no-pager
sudo -n ss -uanp
sudo -n journalctl -u drone-agent.service -b -n 70 --no-pager
sudo -n ls -l /proc/448/fd
systemctl show drone-agent.service -p MainPID -p ActiveState -p SubState
cat /etc/drone/fastdds.xml
cmp /etc/drone/fastdds.xml deployment/cm5/config/fastdds.xml
rg -n '^PX4_|^ROS_' /etc/drone/drone.env
```

- Process output showed PID `448` owned by `drone-runtime` and running
  `/opt/drone/agent-v2.4.2/bin/MicroXRCEAgent serial -D /dev/px4 -b 921600`.
  The container device was `crw-rw---- root dialout 204, 64`.
- The environment file showed `PX4_TRANSPORT=serial`,
  `PX4_SERIAL_DEVICE=/dev/px4`, `PX4_BAUD_RATE=921600`, `ROS_DOMAIN_ID=42`,
  and `PX4_COMPATIBILITY_PROFILE=legacy_1_14_passive`. The deployment helper
  exports `ROS_LOCALHOST_ONLY=1`, `RMW_IMPLEMENTATION=rmw_fastrtps_cpp`, and
  `FASTRTPS_DEFAULT_PROFILES_FILE=/etc/drone/fastdds.xml`.
- The deployed XML matched the repository copy. Its default participant enables
  a custom UDPv4 transport restricted to `127.0.0.1` and disables builtin
  transports. The discovery tests determine what the ROS-side restrictions do.
  They leave the live Agent participant's effective transport settings unverified.
- UDP socket output included `0.0.0.0:7400`, `:7410`, and `:7411` in the
  default domain-0 range and loopback sockets in the domain-42 range
  (`17900`, `17912`, `17913`). Socket ownership was unavailable. The
  daemon-free graph probes provide the domain evidence.
- Reading the Agent's process environment failed with `Permission denied`.
  `sudo -n` returned `a password is required`. The unprivileged journal
  returned `-- No entries --` with a permissions hint, so individual XRCE
  creation log lines were unavailable. The visible `drone-agent.service`
  reported `MainPID=0`, `ActiveState=inactive`, and `SubState=dead` while
  PID 448 was running.

The initial sandboxed probes failed to enumerate interfaces and open UDP
sockets (`Operation not permitted`). The results below come from the
authorized reruns with working networking inside the container.

## ROS 2 discovery and sample probes

Commands below reproduce the probe matrix with daemon-free topic discovery.
The default-transport probe permits discovery on the container's available
interfaces for that process.

```bash
source /opt/ros/humble/setup.bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOG_DIR=/tmp
unset FASTRTPS_DEFAULT_PROFILES_FILE FASTDDS_DEFAULT_PROFILES_FILE SKIP_DEFAULT_XML

for domain in 42 0; do
  ROS_DOMAIN_ID="$domain" ROS_LOCALHOST_ONLY=1 \
    FASTRTPS_DEFAULT_PROFILES_FILE=/etc/drone/fastdds.xml \
    timeout 8 ros2 topic list -t --no-daemon --spin-time 3
  ROS_DOMAIN_ID="$domain" ROS_LOCALHOST_ONLY=0 SKIP_DEFAULT_XML=1 \
    timeout 8 ros2 topic list -t --no-daemon --spin-time 3
done

ROS_DOMAIN_ID=0 ROS_LOCALHOST_ONLY=1 SKIP_DEFAULT_XML=1 \
  ros2 topic list --no-daemon --spin-time 3
ROS_DOMAIN_ID=0 ROS_LOCALHOST_ONLY=0 \
  FASTRTPS_DEFAULT_PROFILES_FILE=/etc/drone/fastdds.xml \
  ros2 topic list --no-daemon --spin-time 3
```

| Domain | ROS-side discovery settings | Result |
| --- | --- | --- |
| 42 | Localhost flag and deployed XML | Only `/parameter_events` and `/rosout` |
| 42 | Default transports | Only `/parameter_events` and `/rosout` |
| 0 | Localhost flag and deployed XML | Only `/parameter_events` and `/rosout` |
| 0 | Localhost flag alone | Only `/parameter_events` and `/rosout` |
| 0 | Deployed XML alone | Only `/parameter_events` and `/rosout` |
| 0 | Default transports | Nine `/fmu/out/` topics and thirteen `/fmu/in/` topics |

The discovered output topic names were `failsafe_flags`,
`position_setpoint_triplet`, `sensor_combined`, `timesync_status`,
`vehicle_attitude`, `vehicle_control_mode`, `vehicle_local_position`,
`vehicle_odometry`, and `vehicle_status`.

```bash
source /opt/drone/releases/a3a0ca8d5c89db4a47b08f0bfc1ab1adf0173945.JN8Thk7g/install/local_setup.bash
export ROS_DOMAIN_ID=0 ROS_LOCALHOST_ONLY=0 SKIP_DEFAULT_XML=1
unset FASTRTPS_DEFAULT_PROFILES_FILE FASTDDS_DEFAULT_PROFILES_FILE

ros2 topic info -v /fmu/out/vehicle_status --no-daemon --spin-time 3
ros2 topic info -v /fmu/out/vehicle_gps_position --no-daemon --spin-time 3
timeout -k 2 12 ros2 topic echo /fmu/out/vehicle_status px4_msgs/msg/VehicleStatus \
  --qos-reliability best_effort --qos-durability volatile --once
timeout -k 1 7 ros2 topic echo /fmu/out/sensor_combined px4_msgs/msg/SensorCombined \
  --qos-reliability best_effort --qos-durability transient_local --once
```

`vehicle_status` reported one publisher with `BEST_EFFORT` reliability and
`TRANSIENT_LOCAL` durability. Its node was identified as
`_CREATED_BY_BARE_DDS_APP_`. This establishes participant and writer
discovery. `vehicle_gps_position` returned `Unknown topic`. Both timed echo
probes exited with status `124` without a sample.

## Compatibility profile and verification

The [compatibility contract](../../deployment/cm5/COMPATIBILITY.md) and
both commit-`a3a0ca8` release manifests select `legacy_1_14_passive`, pinned
to vendor firmware commit `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c`.
The discovered unversioned status, local position, odometry, and failsafe
topics match the contract. The fifth required stream,
`/fmu/out/vehicle_gps_position` (`px4_msgs/msg/SensorGps`), was absent during
the probe. The manifest pin identifies the build inputs.

Read the live controller setting in the existing PX4 MAVLink console:

```text
param show UXRCE_DDS_DOM_ID
uxrce_dds_client status
```

Use the domain-0 default-transport probe above to reproduce discovery without
changing any deployed settings. A production deployment on domain 42 requires
a matching PX4 participant domain and compatible DDS discovery transports on
both sides. Verify the full topic set and confirm receipt of telemetry samples
before treating the pipeline as restored.

No runtime configurations were edited, services restarted or activated,
firmware or PX4 parameters changed, or flight commands executed.
