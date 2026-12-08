# Precision-landing compatibility

The adapter's `PRECISION_LAND` enum describes an observed PX4 mode and a
guarded modern interface. It cannot establish that the flashed controller
includes native precision landing, has a valid global estimate, can ingest
the selected target data, or has the expected vehicle class and fallback.
The passive mission core also requires fresh visual permission and active
PX4 precision-land mode before its visual branch can advance. The current
safety policy always sets visual permission false.
[Safety policy](../../../drone_project/safety_monitor/include/safety_monitor/safety_policy.hpp)

PX4 v1.14 documents precision landing for multicopters with a valid global
position estimate. Its documented external landing-target path uses MAVLink
in the local NED frame. Optical tag pose and a body-frame pose are different
contracts. Verify actual board target, enabled modules, landing behavior for
the airframe, coordinate origin, estimator validity and supported messages
against the exact pinned firmware. The custom controller is
`4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c`; support in stock PX4 or modern SITL
cannot attest what this device can do. [PX4 v1.14 precision landing](https://docs.px4.io/v1.14/en/advanced_features/precland) ·
[Legacy profile](../../../deployment/cm5/COMPATIBILITY.md)

## Pinned DDS topic maps

| Interface in the firmware maps | Modern SITL pin | Custom legacy pin |
|---|---|---|
| Position setpoint triplet | Published | Published |
| Position estimate and vehicle status | Published with the modern schema; deployment resolves the versioned topic names | Unversioned topics published |
| GNSS | `vehicle_gnss` | `vehicle_gps_position`; live writer and sensor validity require target evidence |
| Land-detector, battery, and command ACK telemetry | Present | Absent |
| Native mission-result telemetry or landing-target DDS topic | Absent in inspected map | Absent in inspected map |

The downloaded legacy map matches the SHA-256 in the checked-in pin contract.
A DDS position setpoint triplet describes navigation setpoints, without mission
identity, waypoint success or landing proof. DDS map absence says nothing
conclusive about a separate MAVLink route or the enabled modules on the flashed
board. [Modern pin and map](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/uxrce_dds_client/dds_topics.yaml) ·
[Legacy pin and map](https://github.com/Minderring/PX4-Autopilot/blob/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/src/modules/uxrce_dds_client/dds_topics.yaml)

There is no production vision-to-PX4 target bridge. The ROS camera streams,
TF, StageFeedback and recorder carry observations. A future integration
requires approved firmware access, an independently verified calibration
and frame transformation, synchronized estimator and image data, a
validated loss/fallback policy, and positive landed/disarmed completion
evidence. The current physical profile remains passive-only and cannot
satisfy the landing completion requirement from its current topics.
