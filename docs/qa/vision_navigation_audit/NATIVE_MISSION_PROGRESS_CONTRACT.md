# Read-only PX4 mission progress contract proposal

PX4 Navigator owns route execution. QGroundControl owns plan upload and
operator control. The companion may observe a source-qualified copy of
native progress for diagnostics and recording. Implement it as a separate
observer, with zero outgoing MAVLink traffic, zero FMU-input endpoints and
no mission, command, permission or stage-feedback service. Any deployment
of the observer requires separate transport and safety review.

## Source qualification

- The pinned legacy DDS map has no `mission_result` export. The current
  adapter's normalized flight mode gives mode context only. A compiled schema
  or a native uORB topic does not establish that a matching transport exposes it.
  A future native progress export is a separate change. [Legacy map and gaps](../cm5_firmware_audit/COMPATIBILITY_GAPS.md)
- Evaluate replay of a receive-only copy of the existing QGC MAVLink stream
  first. Use a recorded SITL session, qualified firmware/dialect and verified
  routing direction. `MISSION_CURRENT` provides the active sequence and can
  carry plan ID, total and state when the sender implements those fields.
  `MISSION_ITEM_REACHED` provides a sequence event with no plan ID or source
  timestamp of its own. The exact vendor source zero-initializes both
  messages and sets only `seq`. This leaves plan identity, count and terminal
  status unestablished on that path. Availability on the installed binary
  remains open. [Pinned PX4 sender](https://github.com/Minderring/PX4-Autopilot/blob/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/src/modules/mavlink/mavlink_mission.cpp#L271)
  A passive observer cannot request missing plans, request streams or perform
  a heartbeat handshake. [MAVLink common messages](https://mavlink.io/en/messages/common.html#MISSION_CURRENT) · [Mission protocol](https://mavlink.io/en/services/mission.html)
- Pin the expected vehicle system/component and direction to one approved
  source. Bind observations to the firmware, transport capture, independent
  vehicle session and local observer epoch. Record source time and time
  domain when reported, monotonic receipt time separately, and the capture
  offset for replay. Missing source time permits receipt-fresh diagnostics
  only. Packet sequence wraps and alone cannot identify a reboot or defeat replay.
- Use a nonzero native mission ID when available. For legacy capture, require
  a complete, unambiguous, independently observed QGC plan transaction tied
  to the same vehicle session before using a recorded plan digest. A QGC file
  in isolation, a current item index, an ACK or an assumed item count cannot
  identify the installed plan. Keep plan and progress unknown when the
  available evidence has gaps, including joining mid-session.

## Proposed observation

Publish versioned records containing source identity and session, plan identity
and its evidence class, current sequence, optional reached sequence event,
available item count, native flight mode, native mission result if available,
freshness/validity per field, and reason codes. Allow unknowns independently.
Use an event sequence scoped to the observer epoch for deduplication. Treat
waypoint progress as a sequence of native events. Jumps, repeats, pauses,
resume and out-of-order arrivals are possible and require explicit evidence;
never fill in intervening waypoints. Only associate a reach event with a
known plan when the same accepted plan session spans the event and continuity
is verified. An event can expire while the periodic mission context is fresh.

| Report | Minimum evidence |
| --- | --- |
| Route active / paused | Fresh native mission state, known plan identity and coherent active mode. |
| Item reached | Explicit fresh reach event bound to that plan and session. |
| Route complete | Explicit fresh native terminal completion for that plan and session. Last index or a reach event alone remains progress. |
| Nominal return / failsafe return / external takeover | Independently fresh mode plus native cause or operator evidence for attribution. Bare RTL is `return_cause_unknown`. Missing authoritative takeover evidence stays unknown. |
| Return completed safely | Explicit route/return evidence plus independently fresh landed and disarmed state. Legacy DDS alone leaves this unknown. |
| Unknown or stale | Absent required fields, ambiguous authority, session reset, plan replacement, a discontinuity, or expiry. Clear the derived flags until requalified. |

Configure freshness budgets after measuring each approved stream's cadence
and latency. Expire on a monotonic clock even when bag/simulation time pauses.
Invalidate associations on reboot, stream reset, plan identity change, or
discovery of multiple sources. Record historical observations with their
original timestamps and validity without resurfacing them as current facts.

## Replay acceptance

Exercise mixed vehicle IDs, duplicate and reordered frames, delayed or
missing reaches, legacy zero/omitted extension fields, pause/resume, jumps,
repeated indices, same-length plan replacement, reconnect/reboot, bare RTL,
native failsafe return, manual takeover, missing terminal data and stale
landed/disarmed evidence. Assert emitted validity and reason, and verify no
packets or service calls originate from the observer. Coordinate qualified
capture and expected event labels with the simulation/PX4 reviewer before
implementation. Keep `MissionState` and `StageFeedback` independent.
