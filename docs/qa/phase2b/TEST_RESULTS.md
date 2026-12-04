# Phase 2B test results

Completion review date: December 3, 2026, America/Chicago.
Base `d358f21`; branch `codex/phase2b-px4-preflight`; application revision
`7d4feed`. The completion changes are reports, read-only analysis and evidence
packaging. Application and test source hashes are recorded per campaign.

## Regression checks

| Campaign | Build/schema | ROS checks | Simulation tests | Target assertions |
|---|---|---|---|---|
| campaign1, startup correction before ARM handoff fix | PASS / 272 schemas | 138 passed | 28 passed | Existing fault targets; handoff correction not present |
| campaign2, both corrections | PASS / 272 schemas | 142 passed, no skips/errors/failures | 28 passed | All 8 required current-run target markers |
| completion-campaign, fresh clean repeat | PASS / 272 schemas | 142 passed, no skips/errors/failures | 28 passed | All 8 required current-run target markers |

The increased count includes LAND accepted-without-mode timeout, prior-ACK
replay after timeout, and asynchronous ARM pending-state ordering. The
before-fix `handoff-before/handoff.xml` has exactly one failure, the new handoff
ordering reproducer, with the preceding eleven throw tests passing.
`additional/land-interface.xml` separately records the earlier 43 interface
checks; campaign2 and completion-campaign include the subsequently added test42.

Completed assertion markers cover:

- Preflight command denial and no ARM dispatch.
- Airborne LAND denial, mode without ACK, no automatic adapter retry/disarm.
- Delayed ACK, still pending until a later fresh active LAND status.
- Accepted LAND without mode entry times out; a prior ACK cannot confirm retry.
- Three bounded rejected recovery LAND attempts lead to armed FAULT and never
  forced airborne disarm.
- Stopped attitude publication expires and cannot confirm stabilization.
- ARM response/native lockdown arriving before aggregate pending=false waits
  for handoff and reaches ARMED_WAITING without recovery/disarm.
- Uncertain ARM service reply blocks progress/reset/retry; a late reply cannot
  relaunch, and eventual grounded recovery is separately confirmed.

Passing assertions are contract tests, not proof that adverse physical release
conditions are recoverable. Advancing-old attitude/native samples and permanent
reply loss remain separate proposed work.

## Retained campaign2 SITL checks

Nominal is executed first. Each case has a fresh runtime, full logs, ULog,
generated model hashes, wire ACKs/statuses, mission/native state and independent
Gazebo truth.

| Case | Observed result | Verdict |
|---|---|---|
| valid | Complete native throw, airborne stable LOITER, successful STANDBY | PASS |
| unfavorable_orientation | Ground-height contact at release +0.712 simulated seconds; native LAND entered; armed FAULT | FAIL |
| below_threshold | No native unlock; eventually disarmed/landed ABORTED; command ACK correlation incomplete | FAIL |
| launch_timeout | No release/unlock; guarded disarm, disarmed/landed ABORTED | PASS |
| operator_abort | Continuous readiness not achieved before deadline; remained disarmed in STANDBY; abort action never exercised | INCOMPLETE / FAIL |

The campaign's nonzero suite exit is correct and preserved. The operator-abort
startup timeout is not evidence that its abort behavior passed or failed after
arming. Intermittent readiness/source delivery remains a reproducibility limit.

The nominal `valid` trial records all three guarded command transactions as
confirmed, native armed-lockdown then unlock, physical simulated release and
complete upward trajectory. Peak ground-truth altitude is 7.473 m. Native
detection is observed at release +0.751 s and stabilization at +3.939 s in ROS
receipt elapsed time, followed by independent stable-pose confirmation. Terminal
drone and mission sources are fresh; PX4 is armed, airborne, LOITER, no pending
command or failsafe. This is an observed simulator baseline, not a landing or
physical flight qualification.

The recovery interpretation and source-clock evidence are detailed in
[RECOVERY_FINDINGS.md](RECOVERY_FINDINGS.md).

## Completion campaign SITL checks

The fresh five-case repeat is recorded in
`evidence/completion-campaign/sitl.json` and its complete raw trial tree.
All five execute to a terminal observation. The suite exits **1**, preserving
the two unsafe/unverified outcomes; it is not reported as an all-pass campaign.

| Case | Observed result | Verdict |
|---|---|---|
| valid | Full guarded/native throw, successful STANDBY, stable airborne LOITER | PASS |
| unfavorable_orientation | Ground-height contact at release +0.696 simulated seconds; native LAND entered; armed FAULT | FAIL |
| below_threshold | No native unlock; disarmed/landed ABORTED, incomplete command confirmation | FAIL |
| launch_timeout | No release/unlock; guarded disarm, disarmed/landed ABORTED | PASS |
| operator_abort | Reaches ARMED_WAITING; operator abort before release; guarded disarm, disarmed/landed ABORTED | PASS |

Fresh nominal ground-truth peak is **7.822 m**, release-to-native-detection
observation **0.730 s**, coordinator stabilization **3.737 s**, and independent
stable-pose confirmation **4.399 s**, all latency values in the ROS receipt-time
domain. Terminal sources are fresh with no pending command/failsafe. The prior
operator-abort readiness timeout is preserved; the fresh trial exercises and
passes the actual abort sequence without weakening readiness.

## Clock checks and evidence integrity

The completion campaign passes both the 60.007 s idle preflight probe and the
738.321 s continuous workload probe. Workload maximum absolute wall/steady step
is **9.009 ms**, maximum accumulated offset change **9.015 ms**, maximum sampling
gap **80.236 ms**, zero monotonic regressions and zero steps above the unchanged
50 ms adapter limit. The monitor covers workload completion, all five terminal
source checks pass, and `environment_validated=true`. `flight_safety_passed=false`
remains correct. The wrapper restores `timesync_implicit=Y` and active guest NTP;
no PX4, Gazebo, Agent, native-observer or operator-link child processes remain.

Campaign2's continuous workload probe observed 753.067 s, zero steps above
50 ms, maximum absolute step 0.209251 ms, no monotonic regressions, and maximum
sample gap 74.965 ms. The monitor covered workload completion. Terminal drone
and mission sources are fresh in every trial. This qualifies the measured
environment even though flight safety fails. Host wall/monotonic stability does
not establish agreement between PX4 native time and the DDS timestamp mapping.

`validation.json`, `clock-*.json`, raw ROS XML archive, source hashes and target
coverage are retained for every campaign. The final `RAW_MANIFEST.json` binds
every original evidence file to its SHA256 and byte count, plus the raw archive
SHA256. `archive_evidence.py` reads and hashes every archived member before
compacting review copies; complete live raw trial trees remain available.
The verified archive contains **366 files**, **58,984,133 compressed bytes**.

Pinned native PX4 source/binary, DDS Agent, Gazebo package versions and external
model hashes are in `completion-provenance.json`. Base-comparison evidence
verifies model, scenario, release fixture, adapter and safety contents unchanged.
No physical controller is used. The clock wrapper restores the prior guest
time synchronization settings after the measured run.
