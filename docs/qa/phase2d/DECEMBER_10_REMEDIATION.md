# Phase 2D follow-up · December 10, 2026

The [preflight report](../DEVELOPMENT_PREFLIGHT_REPORT.md#december-10-remediation)
and [machine-readable results](../DEVELOPMENT_PREFLIGHT_RESULTS.json) record the
new campaign. The December 9 campaigns and their failed evidence remain in
the same files.

## Separate host suspension from PX4 time translation

Correlate host power events and the guest clock probe using guest wall time.
Use container steady time to measure coverage and deadlines. Gazebo simulation
time, PX4 native time, Agent wall time and ROS receipt each retain their own
domains. A host clock pass cannot bound the XRCE filter's error when Gazebo
and Agent clocks advance at different rates.

The five December 9 excursions follow four idle sleeps in the repeat and one
in the original campaign. Those events explain the large host/guest clock
discontinuities. In contrast, a translated ACK can be too old at dispatch
even in a stable guest. Its callback receipt, native timestamp, DDS timesync
sample and confirming status are separate evidence. The audited topic lacks
a request ID. Keep the existing fence, source/address checks, timeouts and
post-ACK vehicle-state confirmation.

## Readiness and recovery evidence

The runner records every startup prerequisite, the first blocker and the
observed source watermarks whenever a gate changes or the dwell resets.
Its native query lease and native sample age follow the existing coordinator
contract. Service dispatch rechecks readiness after discovery. The Phase 2B
ARM handoff and powered-release envelope stay in force.

The launch runner retains exact child return codes, shutdown signal history
and ROS child-failure reports. A clean intentional refusal and an abnormal
termination are distinct observations. A missing per-trial terminal state,
contact/trajectory evidence, command transition or workload clock record
cannot earn qualification.

The [later P0 follow-up](../DEVELOPMENT_PREFLIGHT_REPORT.md#december-10-clock-and-ack-follow-up)
adds the reserved-CPU experiment, independent pointwise timing
measurements and the pinned DDS service correlation review.
