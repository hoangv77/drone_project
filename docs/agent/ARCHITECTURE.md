# Architecture and boundaries

Read the relevant component below; use [FILE_MAP](FILE_MAP.md) to locate edits.
The repository root is not a single ROS package. ROS sources are under
`drone_project/`; `simulation/` is tooling, not a colcon package.

## State and command path

```text
PX4 <-> Micro XRCE-DDS Agent <-> firmware-matched px4_msgs
                                  |
                        px4_interface_node
                         /drone/state (10 Hz)
                                  |
                           safety_monitor
                     /drone/safety_status (10 Hz)
                                  |
                      one mission manager
                     /drone/mission_state

modern SITL throw manager -> guarded /drone/execute_command -> PX4 adapter
```

- **`px4_interface_node`** aggregates PX4 telemetry with source freshness and
  exposes `ExecuteCommand`/`SetFlightMode`. A serialized modern command needs
  authorization, a matching terminal ACK and newer confirming active state.
  The legacy build is telemetry-only; the onboard runtime also enforces read-only
  behavior. See [the interface guide](../../drone_project/README.md).
- **`safety_monitor`** turns drone state into phase-specific launch/autonomy
  permissions. Its policy/gate never publishes PX4 commands. Visual landing
  permission remains false pending validated tracker/envelope integration.
- **`state_machine_manager`** has a deterministic, clock-injected mission core.
  `mission.launch.py` is passive; entry actions are informational. The separate
  opt-in `throw_sitl.launch.py` starts `throw_launch_manager`, which uses the
  guarded command service and a read-only native lockdown observer. Run one
  manager/adapter authority per isolated graph.

## Simulation and deployment

- **`simulation`** generates a provisional CAD-envelope model and fresh runtime
  per trial. The release plugin applies the configured release; native PX4 owns
  throw detection/lockdown. Scenario tools collect independent truth and command
  evidence; verdicts determine acceptance, not process exits. Measured mass,
  propulsion, inertia and wing-readiness evidence are still missing.
- **`deployment/cm5`** manages firmware-derived schemas, immutable releases,
  activation/reconciliation, health checks and systemd launch. The onboard launch
  uses a read-only adapter, safety monitor and passive manager; optional vision
  is separate. WSL validation does not establish ARM64 boot/hardware readiness.

## Vision and recording

`drone_project/vision` installs ROS package **`drone_vision`**. Camera images and
exact-stamp `CameraInfo` pass through `camera_gate`, rectification and
`apriltag_ros`; the detection contract checks associated metadata/TF inputs.
The recorder separately manages ROS bags, compressed video and session metadata.
Neither authorizes flight or supplies a validated tracking/landing controller.
See [vision setup and handoff](../../drone_project/vision/README.md).

## Dependencies and clock domains

ROS 2 Humble on Ubuntu 22.04, firmware-matched `px4_msgs`, and XRCE v2 Agent
v2.4.2 underpin the documented lab. Modern SITL adds Gazebo Harmonic 8.15.0,
pinned PX4 and the pinned Python runtime in
[Phase 2A setup](../qa/phase2a/SETUP.md). Vision adds OpenCV/cv_bridge,
`apriltag_ros`/`apriltag_msgs`, TF, rosbag2 and optional FFmpeg.

ROS/system wall time, local monotonic deadlines, PX4 native time and Gazebo
simulated time are distinct. A stable host wall/monotonic clock does not prove
valid DDS source-clock translation. See [safety constraints](SAFETY_CONSTRAINTS.md).
