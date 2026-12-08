# Clock investigation

| Domain | What it establishes |
|---|---|
| Gazebo simulation time | World pose, velocity, contacts, and the release event share a simulation clock. Intervals between those events can be computed directly. |
| PX4 native monotonic time | The SITL GZ bridge derives native time from Gazebo. uORB timestamps and reported native sample age describe that clock. |
| Agent wall and translated DDS source | XRCE applies a smoothed native-to-Agent offset. ROS system time drives adapter dispatch and receipt fences. A translated source stamp depends on the mapping actually applied. |
| ROS sample stamps | The vision gate uses the node's ROS clock, which can follow bag time. This does not qualify the PX4-to-Agent mapping. |
| Local steady time | Receipt leases and deadlines bound local elapsed time across wall-clock adjustments. Native observer query start is a separate wall observation, not the source timestamp. |

A fresh replay of the retained Phase 2B evidence found the same three offsets
of −80.662, −79.948, and −79.348 ms against the coordinator request logs.
Phase 2C established the native/Agent divergence and filter lag mechanism.
The exact event that caused the relative shift was never isolated. The
later 401 timeout has insufficient adapter evidence for the same attribution.
[Phase 2C clock analysis](../phase2c/CLOCK_ANALYSIS.md) ·
[ACK diagnostics](ACK_DIAGNOSTICS.md)

Historical clock qualification remains scoped to each run. The first final
qualified run observed 472.641 seconds of workload clock data and still
expired readiness. The preflight ACK timeout repeat observed 60.993 seconds
and qualified. The follow-up that passed nominal flight also qualified.
Previously stable 59.960-second evidence failed the unchanged 60-second gate.
Host wall/steady qualification cannot establish simulator rate, native epoch,
XRCE offset age, or native request identity. [Phase 2C tests](../phase2c/TEST_RESULTS.md) ·
[Environment qualification](../phase2b/SETUP.md)

For a future investigation, record native and simulator time plus Agent
send/receive wall timestamps and the offset applied at serialization. Report
missing pairs, offset changes, rate changes, round-trip uncertainty, and the
phase of the clock observation. Keep the acquisition stamp, query wall time,
native sample age, and steady receipt/deadline distinct. Demonstrate mapping
bounds on a qualified isolated host during steady, slowdown, and recovery
conditions before any change to correlation is reviewed. [Phase 2D plan](../phase2c/PHASE2D_PLAN.md)

## Integration trace for the next qualified run

The SITL harness records `startup_readiness_trace` alongside the existing
verdict. Entries identify the pre-mode eligibility and post-mode dwell
phases, elapsed local monotonic time, blocked predicates, a dropped dwell
and any polling gap of at least 0.5 seconds (or a regressing observation).
An entry records initial evaluation, predicate or qualification changes,
and observation gaps. The ten-second dwell and all existing inputs are
unchanged. An expired source lease indicates a missing fresh observation
from the harness's perspective. Native calibration and transport failure
still require separately aligned evidence. The trace does not establish
native readiness or independently qualify clock mapping.
