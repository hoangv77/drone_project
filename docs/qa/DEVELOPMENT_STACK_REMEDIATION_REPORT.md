# Development stack remediation

December 10–11, 2026 · `codex/development-stack-remediation`

**Release status remains blocked for autonomous flight, precision landing,
and Throw Launch.** Work was confined to disposable, network-disabled
simulation containers. The physical aircraft and CM5 deployment were outside
the experiment.

The feature starts at `09b8a60d34549cdb968b4fc89b9fd3c5f2a76d76`. The final
test candidate is `25771be45e2e90c59cc1b147e0738b4f0a2d3373`. The first
Docker campaign tested the readiness and shutdown changes at
`f972cfb6c44d8b4b1df68dd3d115606bbb9285e3`.
[Prior preflight report](DEVELOPMENT_PREFLIGHT_REPORT.md) ·
[Phase 2D remediation](phase2d/DECEMBER_10_REMEDIATION.md) ·
[Prior machine-readable results](DEVELOPMENT_PREFLIGHT_RESULTS.json)

## Native command acknowledgment

The pinned PX4 DDS command service selects a native ACK using its command
number and a timestamp watermark before returning DDS request identity.
This leaves an ambiguity with late ACKs generated for earlier instances of
the same command. Commander independently copies the native command's
16-bit `source_component` into ACK `target_component`. That field supports
a bounded diagnostic alternative using the existing schemas.

The [native echo probe](phase2d/native_ack_echo_probe.py) creates a UUID
for a disposable simulation session. It binds a slot derived from that UUID
and a nonreused sequence into the return address. It holds the command
consumer, ACK writer, and status writer constant for the session. It limits
the experiment to two non-actuating `RUN_PREARM_CHECKS` transactions in a
Linux namespace with only loopback. A previous native-echo observation is
replayed in memory into the second request's matcher. The probe applies
the existing address, clock-step, deadline and strict timestamp checks,
requires a native ACCEPTED result, and waits for strictly newer disarmed
PX4 status with passed preflight checks. A successful identity echo
alone leaves the transaction unconfirmed.

The UUID is in the session evidence. The wire carries a finite slot and
sequence. It relies on an isolated DDS namespace, one allocation per
container and a stable simulator route. Reusing a slot across unrelated
sessions in a shared namespace could alias an old response. This is a
diagnostic fixture with no operational command authority. The deployed
command protocol, PX4 firmware and physical legacy profile stay unchanged.
[Native Commander echo](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/commander/Commander.cpp#L2859)

The diagnostic completed two preflight queries in session
`68e2c2d8-57b6-4b10-855f-7ce93dde0a73`. The pinned PX4 ULog independently
records each native `vehicle_command` and `vehicle_command_ack` pair. The
ACK return address exactly matched the request address through DDS.
Replaying the observed first ACK against the second request produced an
address mismatch. Both live transactions failed the strict timestamp
fence. Neither obtained a confirmed result.

| Native return address | Native ACK minus command stamp | Translated ACK minus dispatch | ROS receipt minus dispatch | Fence result |
| --- | ---: | ---: | ---: | --- |
| 45057 (`0xB001`) | +8.509 ms | +8.509 ms | +7.272 ms | 1.237 ms ahead of receipt |
| 45058 (`0xB002`) | +8.000 ms | −105.419 ms | +10.768 ms | 105.419 ms before dispatch |

The second pair's inferred outbound mapping was 113.419 ms smaller than
the effective inbound mapping. The native ACK was newer than the native
command and the callback followed dispatch. The XRCE input template subtracts
the session offset and caps the stamp at current native HRT. The outbound
template adds the current session offset. The captured messages establish
the effective mapping disagreement. They leave the individual contributions
of input capping, time-filter evolution and the clock-relative sampling
position unresolved. The stock schema already contains the 16-bit return
address, so no new PX4 schema or firmware was required for this proof.
[Serializer template](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/Tools/msg/templates/ucdr/msg.h.em#L127)

Two earlier diagnostic attempts are retained. The first rejected the
LinuxKit namespace because its default tunnel interfaces were enumerated.
The fixture now permits only loopback and recognized kernel tunnel
interfaces confirmed down. The next attempt saw a 504.056 ms median
status interval, with 130 of 131 consecutive preflight-ready intervals
at or above 500 ms. It stopped without dispatch. The final diagnostic
required a fresh disarmed, preflight-ready observation at each dispatch.
The operational readiness dwell and command-time fences stayed in force.

All 11 historical rejected PREFLIGHT ACKs target system 1, component 191
and lack a witnessed echo address for an individually allocated
transaction. They retain all
original verdicts. The proposed address allocation can separate two
same-command responses within the fixture. It supplies no new timestamp
tolerance or validated native-to-Agent operating bound. The preceding
read-only pointwise offset measurements had widths of 5.585–22.521 ms.
This test keeps the existing strict source fence, and its observations
cannot extend that independent offset interval to other native events.

## Clock qualification

macOS 27.2.1 (26B131), ARM64, ran Docker Engine 29.7.2 with the
LinuxKit 7.0.12 guest and image `sha256:aa599d4d40df2f5c05989fd90e3b2924754a34a5c9e361cb91aad4b996f6267a`.
The environment used ROS 2 Humble, Gazebo Harmonic (gz-sim 8.15.0), PX4 `97a3c7f01793e2b0b9e5a30425b8e88e69741f27` and Micro
XRCE-DDS Agent v2.4.2. The simulator binary SHA-256 was
`db72ec1e9cf9bf40e9ab504f3c93364ef910f3ff1693eed91e5917ce040c0076`.
The Agent binary SHA-256 was
`ddb3352114db474a12b7514831cbc4a9a49d7387c5571b9f989b5aebc59f9779`. The campaign used a dedicated guest CPU for the probe,
no CPU quota, three build jobs, no competing build, and a temporary
`caffeinate -i` assertion. It recorded host realtime and steady time,
guest schedule and clock observations, Gazebo pose timestamps, PX4
native timestamps, and command/ACK traces. The 50 ms wall step, 50 ms
cumulative offset and 200 ms sampling-gap limits remained in effect.

| Observation | Duration | Maximum step | Maximum offset change | Maximum gap |
| --- | ---: | ---: | ---: | ---: |
| Earlier concurrent guest workload | 625.734 s | 6.774 ms | 7.368 ms | 222.619 ms, fail |
| Earlier serial guest workload | 527.656 s | 1.744 ms | 1.621 ms | 268.614 ms, fail |
| Earlier reserved-CPU guest workload | 556.249 s | 3.776 ms | 3.757 ms | 310.865 ms, fail |
| Current first guest idle, CPU 7 | 60.010 s | 0.897 ms | 0.989 ms | 76.070 ms, pass |
| Current first guest build, ROS and SITL, CPU 7 | 568.234 s | 2.017 ms | 2.863 ms | 93.604 ms, pass |
| Current first host through workload | 631.119 s | 0.357 ms | 1.006 ms | 68.068 ms, pass |
| Final guest idle, CPU 7 | 60.015 s | 0.492 ms | 0.583 ms | 70.481 ms, pass |
| Final guest build, ROS and SITL, CPU 7 | 503.333 s | 0.965 ms | 1.692 ms | 116.368 ms, pass |
| Final host, bracketing the guest campaign | 563.400 s | 0.171 ms | 0.820 ms | 98.982 ms, pass |
| Full final host recording, including after the campaign | 900.029 s | 157.296 s | 157.296 s | 98.982 ms, fail |

Host idle sleep and wake explain the original December 9 wall-clock
steps. The later guest gaps tracked equivalent advances in wall and
steady time. In the earlier reserved-CPU failure an overlapping host
gap and little guest runqueue time supported host or virtualization
scheduling as a possible explanation. The exact earlier scheduling
mechanism remains unresolved. In the first current campaign the longest
guest gap occurred during the build phase at workload +20.853 s, with
7.083 µs guest runqueue wait and no cgroup throttled periods.
`cpu.max` remained `max 100000`. These observations apply to the
measured workloads on this host. The final maximum guest gap occurred
during the ROS tests at workload +325.661 s with zero measured guest
runqueue time. The full host probe retained a 157.296 s wall step after
the guest had finished at 16:16:18 CST. macOS recorded clamshell sleep at
16:21:42 and wake at 16:24:22. The raw host recording and the separately
computed campaign overlap are both retained. Keep the lid open and retain
the existing process-lifetime idle-sleep assertion for future Mac runs.

A separately provisioned native Ubuntu SITL runner was unavailable.
The [native Linux runbook](phase2d/NATIVE_LINUX_SITL.md) describes the tested
runner invocation, matching schema and binary inputs, hardware-free
namespace, CPU separation and retained evidence. The GitHub extended
job remains restricted to a trusted manual main run.

## Readiness and recovery

The SITL coordinator already rejected callback data whose DDS writer
differed from the sole discovered source. It could still act on a cached
sample after that writer disappeared or became ambiguous within its age
lease. The coordinator now verifies the current sole writer at START
and when using cached launch evidence. It fails closed on vehicle or
safety source loss during an active sequence and gates recovery dispatch
on the current vehicle writer. The passive profile and its source-age
rules are preserved.

The scenario runner uses one ground evidence contract for native
preflight, fresh landed and disarmed state, estimator validity, sensor
health, safety ground state and pending commands. It records the
discovered endpoint IDs, source stamps and dwell resets. Replacing a
writer restarts dwell. Dispatch revalidates readiness. Humble Python
exposes endpoint identity through discovery here. The C++ coordinator
continues to check actual callback writer GIDs and enforce authorization.

Fresh scenario results also require an advancing native actuator state
after the terminal observation window starts. Its armed state must agree
with the fresh PX4 vehicle state and its kill/termination bits must stay
clear. Independent simulator trajectory or contact coverage and command
transition evidence remain required. Historical metrics retain their
original verdict semantics. The powered release envelope was preserved.

Both campaigns finished with **0 of 5 qualified scenarios**. The final
campaign observed the native-preflight readiness dwell reset in all five.
It then collected fresh post-fence ROS vehicle and mission state and
independent native actuator state for all five. All five finished
disarmed and landed, all scenario children exited 1 and the supervisory
shutdowns were clean. The nominal launch and commanded recovery transitions
remain unverified.

| Final scenario | Observation | Flight result |
| --- | --- | --- |
| Nominal | Aborted before ARM. Accepted native preflight ACK translated to 6.467 ms before dispatch and was rejected. | Failed |
| Unfavorable orientation | Refused before release under the existing orientation envelope. No command or release was observed. | Failed for flight. Policy refusal verified. |
| Below threshold | Refused under the existing height, velocity and orientation envelope. No command or release was observed. | Failed for flight. Policy refusal verified. |
| Launch timeout | Aborted before ARM. Accepted native preflight ACK translated to 24.295 ms before dispatch and was rejected. | Failed |
| Operator abort | Preflight confirmed. LOITER ACK translated to 24 µs ahead of receipt and was rejected. The scenario never reached the intended operator-abort point. | Failed |

In the first campaign, nominal preflight and LOITER completed, then the
mission failed the PX4 health/source/estimator guard before ARM. The
launch-timeout and operator-abort cases stopped on mode and preflight
ACK timing, respectively. The archived armed-FAULT and early ground-contact
failures keep their original verdicts. The earlier timing fixture and
existing C++ ROS integration tests cover missing ACKs, rejected airborne
LAND, lost telemetry and the scenario's failure to confirm recovery.

## Simulator shutdown

The historical unfavorable-orientation failure exited with scenario-child
`SIGABRT` and a C++ terminate message. The stack now enables Python
fatal-signal stack output for the scenario child and retains signed exits
and the shutdown signal history. The isolated Gazebo probe uses the original
unfavorable-orientation world inputs and the same four subscriptions.
It repeatedly creates, uses and closes the binding inside separate Python
processes. The diagnostic invocation builds a debug-symbol terminate
handler for native backtraces if termination recurs.

The unfavorable-orientation trial completed with a regular policy refusal
in the first current campaign. All 24 isolated teardown repetitions
received Gazebo pose traffic, completed subscription teardown and exited
0. No repetition produced a signal, timeout or native terminate frames.
The original scenario child exit `-6` and C++ stderr are preserved in
the evidence. A deterministic supervisor regression confirms it retains
`SIGABRT` and sends no further signal to the exited process. The normal
close path was exercised. The diagnostic used the distribution Gazebo
binding with a debug-symbol terminate handler. ASan and UBSan exercised
the project safety policy. The earlier native cause remains unresolved.

## Regression results and remaining blockers

| Check | Result |
| --- | --- |
| Modern ROS/C++ suites, including the new ambiguous-source test | 156 passed |
| Legacy ROS/C++ suites | 104 passed |
| Simulation, mission observer, clock and process fixtures | 62 passed in Linux |
| Historical evidence and native ACK fixtures | 13 passed |
| Deployment and schema | 40 passed, 2 skipped in the offline run |
| Disconnected legacy ROS passive launch/interlocks | 1 passed, covers one offline skip |
| Vision, including ROS integration and empty-bag detection | 18 passed |
| Safety policy with AddressSanitizer and UndefinedBehaviorSanitizer | 23 passed |
| Gazebo unfavorable-orientation subscription teardown | 24 passed |

The systemd user-manager restart test was skipped in the available
container. Both exact PX4 message sets were verified. The modern profile
verified 272 schemas. The reviewed CM5 legacy profile at vendor commit
`4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` verified 184. The CM5 profile,
runtime adapter, recorder safeguards, release envelope and release-gate
documents match the starting revision.

Evidence contains the schema checks, readiness traces, command and native
ACK logs, per-scenario truth and state records, clock probes, child exits,
and the preserved failure logs. The archive readback verified all
408 members, including the SHA-256 manifest. On the development PC
it resides at `.phase6/evidence/DRONE_DEVELOPMENT_STACK_REMEDIATION_2026-12-10_25771be.tar.gz`.
The archive SHA-256 is `04d39271403e931c7609da70437ca8aa58b0105d3c4cb025b326180b89a05f71`.

The [fast candidate workflow](https://github.com/hoangv77/drone_project/actions/runs/48658969217)
passed. The native ULog readback used the pinned simulator log. An initial
readback invocation failed on pip option order and its log is retained.

The release remains **blocked**. Recovery qualification still requires an
admitted nominal stabilization and verified timeout and operator-abort
transitions. The out-of-envelope refusals preserve the existing powered
release policy. Native Linux clock qualification, an operating clock
bound at ACK generation and an operationally trustworthy command
identity remain open. The historical SIGABRT remains unresolved.
Precision landing and Throw Launch remain closed under the existing
Phase 8.5 gates.

## Recommended next development tasks

1. Qualify native-to-Agent timing on a dedicated, hardware-free Ubuntu
   runner. Measure a trustworthy command and ACK generation interval during
   XRCE startup, simulator slowdown and pause. Keep the existing fences and
   require independently fresh confirming state before authorization.
2. Rerun nominal stabilization, launch timeout and operator abort once
   the runtime ACK ambiguity is resolved. Require evidence for every
   commanded transition and the approved terminal state.
3. Capture a symbolized Gazebo/Python teardown failure with the full
   scenario lifecycle on native Linux. Keep the retained `SIGABRT` issue open
   until the failure mechanism is reproduced or otherwise established.
