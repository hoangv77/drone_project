# Navigation status

The passive mission core provides STANDBY, PREFLIGHT, ARMED_WAITING,
THROW_LAUNCH, STABILIZE, SEARCH_TAG, TRACK_TAG, PRECISION_LAND, RECOVERY,
ABORTED, and FAULT. The onboard launch is monitor-only with stage feedback
disabled. The optional modern throw coordinator treats fresh stabilized
airborne LOITER as throw-stage success and ends there. The passive visual
path is a future branch of the deterministic core. [Mission manager](../../../drone_project/state_machine_manager/README.md) ·
[MissionState](../../../drone_project/state_machine_manager/msg/MissionState.msg)

The PX4 adapter represents active MISSION, LOITER, RTL, LAND, and
PRECISION_LAND modes and publishes normalized position/failsafe/readiness
telemetry subject to each firmware profile. The passive core accepts
MISSION as a valid externally controlled flight mode. It stops normal
progression on native RTL/LAND or manual takeover and awaits externally
observed recovery. Native PX4 and QGroundControl own route planning,
upload, and navigation. [Adapter source](../../../drone_project/px4_interface_node/src/px4_interface_node.cpp) ·
[PX4 v1.14 Mission mode](https://docs.px4.io/v1.14/en/flight_modes/mission)

MissionState exposes local mission ID, transition sequence, outcome,
active flag, freshness, timing and last rejection. It carries no PX4
mission-item index, plan identity, waypoint reached, or native mission
completion evidence. StageFeedback is scoped to the current internal
state/mission and has no waypoint or return-complete event. A read-only
handoff review should first verify that the approved firmware/transport
exports native plan progress and completion, and distinguish a route
return, an abort/failsafe return, and an external takeover. [StageFeedback](../../../drone_project/state_machine_manager/msg/StageFeedback.msg)

Passive PRECISION_LAND reports SUCCEEDED only after fresh status and
land-detector evidence shows disarmed and landed, with no pending command
and recent healthy safety telemetry. External safe recovery ends ABORTED.
The separate modern Throw Launch result is limited to stabilized airborne
LOITER, with no claim of full mission completion. The physical legacy
bridge lacks a verified landing subscription, so it cannot prove this
ground-completion contract today. [Mission core](../../../drone_project/state_machine_manager/src/mission_machine.cpp) ·
[Compatibility profiles](../../../deployment/cm5/COMPATIBILITY.md)
