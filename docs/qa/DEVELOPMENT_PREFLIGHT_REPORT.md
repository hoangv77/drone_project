# Development preflight SITL report

The [December 10–11 development stack remediation report](DEVELOPMENT_STACK_REMEDIATION_REPORT.md) records the latest readiness, native ACK and SITL qualification results.

December 9, 2026 · `codex/development-preflight-sitl`

## Safety disposition

Autonomous flight qualification remains blocked. The two live attempts
reproduced four dispatch-fence ACK rejections in preflight and recovery. The adapter
kept both transactions unconfirmed. The existing release envelope remained in
force. Physical flight, precision landing and Throw Launch release gates remain
closed. The development work used no aircraft, physical serial endpoints or
flight-controller connections.

## Environment and source revisions

| Source or runtime | Revision and scope |
| --- | --- |
| GitHub `main` and feature base | `c6e4a23390e0d5a7d28b1e8277eedd54827b895e` |
| Development evidence reviewed | Phase 2D `d249eafb65f5c5d0e1f44eb9e494347de7fca521`, software-audit integration `f2454404898f8439cf17742b0137bd1f28ffe388`, Phase 8.5 safety remediation `cf4191f99ac450a9fcd3bfb3c98cca6c1b76b08f`. GitHub listed no branch named `development`. |
| Latest CM5 software-only audit | `dfd837fd9ca697eefaf629675eb9ecdf8e44289f`. Reviewed its retained ACK and recovery evidence, ROS shutdown finding and proposed workflow patch. The CM5 checkout was excluded from this work. |
| Simulator firmware and schema | PX4 `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`, `modern_px4`. The lab prepared 271 firmware message definitions and verified 272 installed schema entries. The SITL binary SHA-256 was `db72ec1e9cf9bf40e9ab504f3c93364ef910f3ff1693eed91e5917ce040c0076`. |
| Development runtime | macOS arm64 host with Ubuntu 22.04 arm64 Docker image `phase2b-local:runtime`, ROS 2 Humble, Gazebo Harmonic and Micro XRCE-DDS Agent v2.4.2. Agent binary SHA-256 `ddb3352114db474a12b7514831cbc4a9a49d7387c5571b9f989b5aebc59f9779`. The lab import check verified pymavlink 2.4.50, fastcrc 0.5.0 and lxml 4.8.0. |
| Isolation | Fresh containers used `--network none`, no published ports, no host network or device mappings, all capabilities dropped, and loopback-only ROS and Gazebo. The source mount was read-only and the evidence directory was the writable host mount. |

Reviewed the [Phase 2C clock investigation](phase2c/CLOCK_ANALYSIS.md), [Phase 2C safety report](phase2c/REPORT.md),
[Phase 2D evidence](https://github.com/hoangv77/drone_project/blob/d249eafb65f5c5d0e1f44eb9e494347de7fca521/docs/qa/phase2d/REPORT.md),
[CM5 software-only audit](https://github.com/hoangv77/drone_project/blob/dfd837fd9ca697eefaf629675eb9ecdf8e44289f/docs/qa/CM5_SOFTWARE_ONLY_AUDIT.md),
and [Phase 8.5 release gates](phase8_5/RELEASE_GATES.md).

## Command timing and recovery

Each adapter ACK callback now has an independent local observation number and
records the pending request at receipt, including ACKs received after a
transaction closes. The adapter records the translated stamp, wall and monotonic
receipt, and the terminal adapter result with the last status and accepted ACK
stamps. The runner records receive-side DDS ACK and timesync observations,
Gazebo pose timestamps, and native timestamp, source age and query wall time.
The offline analyzer links ignored rows to their evidenced predicates and
preserves raw line numbers and log hashes. The pinned uORB ACK contains command
and destination fields. It has no native transaction identifier. The local
observation numbers identify log rows only.
[PX4 VehicleCommandAck](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/msg/versioned/VehicleCommandAck.msg)

Gazebo drives the PX4 simulated monotonic clock. uORB logs carry native sample
timestamps. The XRCE client translates those timestamps using its smoothed
native-to-Agent estimate. The local ROS adapter checks the translated source
stamp against a system-clock dispatch fence and uses steady time for expiry.
Native age, Gazebo time and receipt wall time are retained as separate
observations. The adapter now samples dispatch wall and steady time together
and captures ACK receipt before checking the transaction. The configured
watermarks, source/address checks, timeouts, and source-newer confirming status
remain required.
[PX4 XRCE client](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/uxrce_dds_client/uxrce_dds_client.cpp)

Historical replay reproduced the `−80.000 ms` adapter fixture and three Phase 2B
recovery deltas of `−80.662`, `−79.948` and `−79.348 ms` against coordinator log
times. The four new failures below have both adapter dispatch and ACK receipts.

| Scenario and attempt | Adapter evidence | Native and timing evidence |
| --- | --- | --- |
| First attempt: launch timeout, recovery DISARM | Request 4, command 400, ACK observation 5. Source stamp `−50.694 ms` from the fence. Callback arrived `+1.439 ms` after dispatch. Terminal result was ACK timeout. | Native ACCEPTED at `44.064 s`. The ROS stamp equals that native stamp translated by the nearest logged smoothed estimate. The nearest DDS timesync sample showed `51.347 ms` estimated-minus-observed offset. Landed/disarmed telemetry was fresh but the attempt failed its command-evidence gate. |
| First attempt: operator abort scenario, preflight | Request 1, command 401, ACK observation 2. Source stamp `−2.425 ms` from the fence. Callback arrived `+6.034 ms` after dispatch. Terminal result was ACK timeout. | Native ACCEPTED at `26.672 s`. The nearest DDS sample at `26.780 s` showed `8.862 ms` estimated-minus-observed offset. The scenario stopped before arming and never reached the operator-abort step. |
| Repeat: nominal preflight | Request 1, command 401, ACK observation 2. Source stamp `−97.906 ms` from the fence and receipt `+13.340 ms` after dispatch. Terminal result was ACK timeout. | Native ACCEPTED at `22.892 s`. The ROS stamp equals that native stamp translated by the nearest logged estimate. The mapping error sample was `111.095 ms`. |
| Repeat: launch timeout scenario, preflight | Request 1, command 401, ACK observation 2. Source stamp `−5.585 ms` from the fence and receipt `+3.377 ms` after dispatch. Terminal result was ACK timeout. | Native ACCEPTED at `76.992 s`. The ROS stamp equals that native stamp translated by the nearest logged estimate. The mapping error sample was `9.113 ms`. |

The request fence was the only evidenced rejection predicate on all four
adapter rows. Three translated stamps exactly match their candidate native
stamp and nearest logged estimate. In the first operator-abort scenario, the
translated offset differs by 27 microseconds from the nearest logged estimate.
These observations reproduce XRCE filter lag during changes in relative
Gazebo/native and Agent clock progress. The timing samples do not bound the
mapping error or independently bind arbitrary wire ACKs to request IDs. Keep
the fence closed pending a qualified mapping bound or version-matched native
correlation. Accepted ACKs still require fresh confirming state. The first
nominal run recorded three preflight, mode and ARM confirmations with strictly
newer status stamps.

The historical native ARM handoff race was already corrected in Phase 2B. An
accepted ARM service reply could arrive before the aggregate pending state
cleared. The coordinator now waits for both events within its existing bound.
The disconnected regression reproduced that ordering and guarded against
progression while ARM was uncertain.
[Phase 2B ARM handoff](phase2b/ARM_HANDOFF_ROOT_CAUSE.md)

The runner now records the first blocking readiness prerequisite and each
continuous-dwell reset. All five first-attempt trials showed a short initial
ready interval followed by native preflight loss and a complete uninterrupted
dwell after recovery. In the repeat, the launch-timeout scenario reset dwell
repeatedly on unhealthy safety telemetry and stale vehicle state. Startup
qualified at 83.682 s before preflight timed out. Fixtures also cover missing prerequisites, stale or
delayed observations, readiness loss after qualification, fail-closed fault
persistence, ARM handoff, delayed and reordered ACKs, transition timeout,
and absent terminal evidence. The verdict now fails any trial with positively
observed post-release contact, including reports with optional diagnostics.
The retained powered adverse ground impact/armed FAULT remains FAILED.

## Live SITL results

Both attempts passed their 60-second idle check and failed workload clock
qualification. The first recorded one `81.055 s` wall/steady discontinuity
before the trials over a 552.014-second workload. The repeat recorded four
steps above 50 ms, with a largest step of `121.802 s` and a maximum offset change
of `190.311 s` over 559.964 seconds. The environment's workload-clock
discontinuities remain unresolved. The local campaigns executed ten cases
and earned zero qualification passes.

| Scenario | First attempt | Repeat |
| --- | --- | --- |
| Nominal | Scenario PASS. Fresh armed, airborne LOITER, independent stabilized trajectory, command/state evidence, and no prohibited contact. | FAILED. Preflight ACK missed the fence. Fresh ground/disarmed abort before release. |
| Unfavorable orientation | Flight FAILED. Launch refused under the existing envelope, with fresh ground/disarmed telemetry. The process then emitted `terminate called without an active exception` and returned 250. | Flight FAILED. Launch refused with fresh ground/disarmed telemetry. The process abort did not recur. |
| Below threshold | Flight FAILED. Launch refused under the existing envelope. Fresh ground/disarmed telemetry recorded. | Flight FAILED. Same policy refusal and fresh ground/disarmed telemetry. |
| Launch timeout | FAILED. Fresh ground/disarmed abort observed, but the recovery DISARM ACK missed the correlation fence. | FAILED. Preflight ACK missed the fence after repeated readiness resets. The scenario ended disarmed and landed before arming. |
| Operator abort | FAILED before the abort step. Preflight ACK missed the correlation fence. Fresh ground/disarmed abort observed. | Scenario PASS. All four command/state confirmations and fresh landed/disarmed abort evidence. |

Both per-trial passes came from unqualified campaigns. Unsupported powered
adverse cases were never released and remain flight failures. The prior
armed-FAULT and ground-impact evidence remains in the historical record.

## Mission observer

The simulation-only observer replays regular JSONL capture files and emits JSON
observations. It has no MAVLink transmit transport, ROS services, PX4 command
endpoints or landing authority. The capture owner supplies the vehicle session,
monotonic receipts and capture order. The observer filters by session,
system/component and packet order, expires fields on monotonic time, and
discards observations on capture continuity loss. MAVLink packet sequence wraps
and does not prove vehicle identity across reconnects. Start a new observer
for each independently identified session.

The pinned modern PX4 sender populates `MISSION_CURRENT` mission ID, count and
native state. The pinned pymavlink common decoder omits the mission ID extension.
The observer reads it from the CRC-checked MAVLink 2 payload using the pinned
layout. A legacy or truncated frame without that ID leaves plan identity
unknown. Only an explicit native COMPLETE for a known plan reports route
completion. A current index or unbound `MISSION_ITEM_REACHED` event cannot
complete a route. RTL reports unknown cause. LAND mode stays observational.
Fresh grounded and disarmed evidence after a LAND/RTL observation is tracked
independently from route completion. Loss and timeout remove confirmed status.
The tests simulated waypoint progression, pause and resume, packet wrap,
reorder and replay, plan change, RTL, LAND, ground evidence expiry and CRC failure. A live,
version-matched waypoint/RTL capture and independent review remain open.
[PX4 mission sender](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/mavlink/mavlink_mission.cpp) · [MAVLink mission fields](https://mavlink.io/en/messages/common.html#MISSION_CURRENT)

## Automated checks and evidence

| Check | Result |
| --- | --- |
| Matching-profile disconnected ROS and C++ | 155 reported checks, 0 failures, 0 errors, 0 skipped. Each live campaign independently repeated these 155 and recorded all required focused assertion markers. |
| Matching legacy passive ROS and C++ | 103 reported checks passed, with zero skips. The separate disconnected passive launch and command interlock test passed, and all three children exited cleanly. |
| Deterministic simulation and mission suite | 48 passed using the pinned replay wheels and matching PX4 source. The first live snapshot ran 37 checks and the repeat ran 47. The final standalone suite verified all 48, including pause and resume. |
| Phase 2D retained-evidence replay | 7 passed, including historical verdict, digest, fence rejection, and terminal and ACK observation identity checks. |
| Disconnected deployment suite | 37 reported, 35 passed, 2 skipped. Both exact firmware source pins ran. The legacy passive profile verified 184 schema entries at `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c`. Skips covered the optional sourced passive overlay and a systemd user manager in this particular suite. |
| Synthetic vision ROS | 10 of 11 passed with the corrected overlay. Bag playback timed out after rosbag reported that its metadata listed no topics. This matches the empty-bag failure documented in the CM5 audit. The recorder was outside this change. Earlier overlay import errors and the corrected test logs are retained. |
| CI | The CM5 audit's pending workflow patch was applied and extended on the feature branch in `68f754d6ff7c0722214791355e7d102e143fe204`. The hosted fast check passed on the workflow and refinement commits with retained simulation, historical replay, deployment and vision logs. Extended qualification remains a manual trusted-main check on the dedicated runner. [GitHub Actions run 12](https://github.com/hoangv77/drone_project/actions/runs/48408021836) · [GitHub Actions run 13](https://github.com/hoangv77/drone_project/actions/runs/48413087263) |

The [machine-readable evidence summary](DEVELOPMENT_PREFLIGHT_RESULTS.json)
records scenario outcomes, input and raw-evidence digests, clock results, and
trace references. Raw trial metrics, ROS/Agent/SITL logs, ULogs, generated
schema provenance, and ROS XML are kept in the local evidence archive. Its
235 entries were verified against the manifest. Archive SHA-256
`f45a460d838dd8717a3d32b37d1c4223c0faeb280d6e8d58f8a3b9b2b3955cc0`. The
original Phase 2B/C evidence remains in its historical paths.

## Reproduce

Use Ubuntu 22.04, ROS 2 Humble, a prebuilt Gazebo Harmonic PX4 SITL matching the
pin above, the v2.4.2 Agent, and an offline wheelhouse containing
[`requirements-lab.txt`](../../drone_project/simulation/requirements-lab.txt).
Start a disposable container with `--network none` and no device, socket or
host-network mounts. Mount the repository read-only and copy it into a
writable checkout before running. The harness needs Git metadata to identify
tracked inputs. The local container staged the repository's `drone_project`
and `deployment` inputs in a fresh Git index.

```bash
export ROS_LOCALHOST_ONLY=1 GZ_IP=127.0.0.1 PYTHONNOUSERSITE=1
export PIP_NO_INDEX=1 PIP_FIND_LINKS=/offline-wheelhouse
python3 drone_project/simulation/tools/run_lab_validation.py \
  --px4 /inputs/firmware-modern --agent /agent/bin/MicroXRCEAgent \
  --output /evidence/new-campaign
```

Use a new output path. The trusted extended workflow runs the same harness
in a loopback-only network namespace and uploads evidence even on failure.
See [Phase 2B environment qualification](phase2b/SETUP.md) for WSL time
authority and [Phase 2D replay tests](phase2d/test_retained_evidence.py) for
offline historical reproduction. For mission replay, supply one hex MAVLink
frame per JSONL row with `session`, `index`, `received_s` and `frame_hex`.
The observer accepts an optional `observed_s` and explicit end-of-replay time
for delayed-message and loss-of-observation checks.

## Remaining simulation blockers

- Provision a clock-qualified isolated host and rerun the existing gates. Keep the observed process abort open until its source is identified.
- Establish a bounded native-to-Agent map and native request identity, or an
  equivalent validated correlation mechanism. Capture exact serialization
  offset and timing through slowdown, recovery, and startup events.
- Confirm recovery with all command transitions, fresh landed/disarmed
  sources, and independent trajectory/contact coverage inside a separately
  reviewed envelope. The unsupported powered adverse cases remain outstanding.
- Integrate and revalidate the audited recorder evidence fix before a clean extended ROS run. The baseline can report a finished session with an empty bag.
- Verify the read-only observer with an isolated, version-matched native
  waypoint and RTL capture. Keep precision landing and Throw Launch gated.

## December 10 remediation

Branch `codex/development-sitl-safety-qualification` starts at the published
December 9 commit `a75b2ce1419a7e88e56cbfef1743a27880d6f061`. The workspace's
existing CM5 worktree was left alone. Latest inspected `main` was
`0a82c99448fa266fa52a82ce30d8edd69c656f12`.
The candidate runtime changes are in `ef0ae5a802f1d4a7112abd26c62b63eedc09e0cf`.
The CI branch filter is in `922b9c40f1cee34144b318ae0bc5da7f9643a052`.
[Phase 2D follow-up](phase2d/DECEMBER_10_REMEDIATION.md)

### Host clock and simulator revisions

The retained wall timestamp of every December 9 guest clock excursion follows
a macOS **idle sleep and wake** in the host's power log. The underlying sleep
durations are close to the guest step sizes. The elapsed time between wake and
the guest's recorded step is consistent with a delayed guest correction after
resume. The historical evidence identifies host suspension as the contributor
to the large steps. The exact hypervisor correction path and the contribution
of other workloads remain unverified.

| Guest step | Host idle interval, America/Chicago | Guest wall-clock observation |
| --- | --- | --- |
| 81.055 s | 15:21:06–15:22:29, 83 s | 15:22:30.583 |
| 5.538 s | 15:39:20–15:39:27, 7 s | 15:39:50.366 |
| 16.683 s | 15:41:43–15:42:02, 19 s | 15:42:07.106 |
| 46.287 s | 15:44:20–15:45:08, 48 s | 15:45:23.359 |
| 121.802 s | 15:47:24–15:49:27, 123 s | 15:49:55.176 |

A temporary `caffeinate -i` process held the macOS idle-sleep assertion during
the probes and campaign. This was a process-lifetime change. The host ran
macOS 27.2.1 build 26B131. Docker 29.7.2 arm64 ran image
`sha256:aa599d4d40df2f5c05989fd90e3b2924754a34a5c9e361cb91aad4b996f6267a`
with LinuxKit 7.0.12 and `arch_sys_counter`. The image contains Ubuntu 22.04,
Gazebo Harmonic, `libgz-sim8` 8.15.0, ROS 2 Humble `rclpy` 3.3.22 and
Micro XRCE-DDS Agent v2.4.2. PX4 and the Agent matched both December 9 binary
hashes. The build checked 272 modern and 184 legacy message contracts at the
same firmware pins. The pinned wheels remained pymavlink 2.4.50, fastcrc 0.5.0
and lxml 4.8.0. The development computer exposed one Docker Desktop runtime
and no independent preprovisioned Linux simulator.

| Probe | Steady duration | Largest wall/steady step | Maximum offset change | Largest sampling gap |
| --- | ---: | ---: | ---: | ---: |
| Host paired probe | 185.010 s | 0.176 ms | 0.850 ms | 59.174 ms |
| Guest idle | 60.054 s | 0.713 ms | 0.853 ms | 56.662 ms |
| Guest sustained CPU load | 120.008 s | 1.290 ms | 1.290 ms | 55.113 ms |
| Current campaign preflight | 60.031 s | 1.128 ms | 1.233 ms | 55.931 ms |
| Concurrent-build campaign workload | 625.734 s | 6.774 ms | 7.368 ms | **222.619 ms, failed** |
| Host overlapping the live trials | 317.612 s | 0.388 ms | 1.324 ms | 66.958 ms |
| Serial repeat preflight | 60.001 s | 3.349 ms | 3.522 ms | 56.266 ms |
| Serial repeat workload | 527.656 s | 1.744 ms | 1.621 ms | **268.614 ms, failed** |
| Host through serial repeat | 590.193 s | 1.377 ms | 1.502 ms | 116.865 ms |

The first workload had no step over 50 ms and no historical-scale drift.
Its sole clock failure was a 222.619 ms guest sampling gap at workload
89.750 s during concurrent modern and legacy builds. The wall-minus-steady
step at that gap was under 1 μs. This is consistent with a guest scheduling
delay. The macOS power log had no sleep or wake event during the campaign.
A repeat ran without a competing container build. The host probe passed
across that run. The guest nevertheless missed the sample gap limit once,
at workload 310.570 s and 14:58:24.155 local time, before the first trial.
The step in wall-minus-steady at that point was under 1 μs. The
uninterrupted guest sample cadence required for the complete campaign
remains unqualified. A preprovisioned isolated native-Linux host was
unavailable for comparison.

The original 50 ms step, 50 ms cumulative offset, 200 ms sampling gap and
workload coverage requirements remain in use. Follow the
[isolated macOS runner instructions](../../drone_project/simulation/README.md#workload-clock-qualification-on-macos).
The core simulator ran with Docker networking disabled, no published ports,
no host devices and loopback-only ROS, DDS and Gazebo.

### ACKs, readiness and recovery

The adapter now records steady-time dispatch next to every wall-time fence.
The offline replays still reproduce the historical stale ACK failures.
Fixtures cover delayed, duplicate, reordered, wrong-address, stale and future
observations. The adapter's correlation acceptance criteria and fresh
confirming-state requirement are unchanged. The pinned topic includes no
independent request ID, and the smoothed native-to-Agent mapping lacks a
validated error bound. A callback received after dispatch cannot prove
association with that request.
In the first December 10 run, three native ACCEPTED preflight ACKs reached
ROS after dispatch and failed the same request-fence predicate. The nearest
native DDS timesync samples differed from the applied translations by
47–213 μs and showed estimated-minus-observed offsets of 9.486, 53.166 and
69.452 ms. These are diagnostic matches, independent of the guest probe's
earlier scheduling gap. The observed offset does not bound other ACKs.

| Case | Source minus dispatch | Callback receipt minus dispatch |
| --- | ---: | ---: |
| Nominal | −2.367 ms | +7.625 ms |
| Launch-timeout preflight | −50.590 ms | +2.907 ms |
| Operator-abort preflight | −65.911 ms | +4.052 ms |

The serial repeat reproduced two older-than-dispatch ACKs and one
future-at-receipt ACK. The nominal ACCEPTED ACK appeared 11.169 ms after
the fence and 198 μs ahead of callback receipt. Its translated stamp
exactly matches the logged native timestamp and nearest DDS offset.
The launch-timeout and operator-abort cases had preflight ACK stamps
89.720 ms and 58.960 ms before dispatch. Ignoring the fence or accepting
small future stamps would bypass established correlation criteria.
No protocol-level replacement was validated.

The readiness trace records all dwell prerequisite flags and their source
watermarks, even if the first blocker stays the same. The runner requires an
advancing native query within the existing 1.2-second lease, a valid native
sample age, and disarmed lockdown evidence. The runner rechecks startup
readiness after discovering the service and before dispatch, and rejects stale
aggregate observations before its LOITER setup request. The previous ten-second
dwell, 90-second startup bound and Phase 2B ARM handoff stay in force.
In the first new campaign, four trials reset dwell when native preflight
and ready-to-arm dropped. The below-threshold trial stayed blocked on stale
vehicle status, then unhealthy landing evidence, until 70.35 s and
finished the dwell at 80.54 s. Unsupported
profiles remain refusal cases and cannot count as powered adverse recovery.

### SITL and process abort

| Scenario | Concurrent-build run | Serial repeat |
| --- | --- | --- |
| Nominal | FAILED. Preflight ACK older than dispatch. Aborted disarmed and landed before release. | FAILED. Preflight ACK 198 μs ahead of receipt. Aborted disarmed and landed before release. |
| Unfavorable orientation | FAILED for flight. Unsupported plan refused before release. Disarmed and landed. | Same refusal and safe ground observation. Clean process exits. |
| Below threshold | FAILED for flight. Unsupported plan refused before release. Disarmed and landed. | Same refusal and safe ground observation. Clean process exits. |
| Launch timeout | FAILED. Preflight ACK older than dispatch, so armed timeout and recovery sequencing were never reached. | Same failure path with a different measured ACK delta. |
| Operator abort | FAILED. Preflight ACK older than dispatch, so operator abort was never reached. | Same failure path with a different measured ACK delta. |

All ten trials recorded fresh landed/disarmed telemetry and fresh mission
state. The three preflight failures in each campaign lacked confirmed
command transitions. Neither campaign earned a scenario or qualification
pass. Independent simulation evidence remains in the raw trial metrics.
No powered adverse trial was admitted.

The December 9 code had one path returning a child status directly: the
scenario Python process. The recorded shell code 250 therefore identifies
its `SIGABRT` status, and the inherited stderr contains the C++ terminate
message after the metrics were written. Its exact native frame is unverified.
No core was retained and the image has `addr2line` but no native debugger or
symbolized Gazebo transport build. Gazebo transport teardown is a hypothesis.
New process evidence identifies the scenario and each dependency, preserves
its stderr, retains signed return codes, and fails unknown or forced teardown.
Both December 10 runs recorded clean exits in all ten trials, including
each policy refusal. The earlier abort remains open.

### Integrated fixes and verification

The branch selectively applied the safety freshness commit `727d1d6`, the
timestamp and recorder commit `7b9afa6`, and deployment test paths from
`dfd837f`. These require advancing adapter source stamps for permission,
preserve integer-nanosecond image identity, bound discovery, reject empty or
malformed rosbag metadata, and assert the three passive ROS child exits.
The passive profile selection, firmware contract, and release permissions were preserved.
The existing read-only mission observer gained reconnect coverage. No suitable
version-matched waypoint/RTL capture was found in the tracked or retained lab
evidence, so native replay remains open.

| Current independent software suites | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Modern ROS and C++ | 155 | 0 | 0 |
| Legacy ROS and C++ | 103 | 0 | 0 |
| Modern and legacy passive launch interlocks | 2 | 0 | 0 |
| Deterministic simulation and mission replay | 52 | 0 | 0 |
| Retained Phase 2D replay | 7 | 0 | 0 |
| Deployment and both pinned schemas | 40 | 0 | 2 |
| Vision ROS, recorder, and unit suite | 18 | 0 | 0 |
| Safety policy ASan/UBSan | 23 | 0 | 0 |

Deployment skips were the optional passive test in the unsourced offline run
and the live systemd user-manager fixture. The passive fixture ran separately.
The listed suites report 400 passes, zero failures and two skips. Counts omit
repeat CTest runs and the separate live flight verdicts.
The modern suite retained all 19 focused assertion markers, including
lost or delayed LAND responses, native freshness, uncertain ARM and the
Phase 2B handoff. The ASan/UBSan run covered the application safety policy
with matching generated headers. The packaged Gazebo library was outside
that sanitizer run.
The [GitHub fast check on the candidate](https://github.com/hoangv77/drone_project/actions/runs/48643331924)
passed. The extended job remains manually dispatched from trusted main.

The [results manifest](DEVELOPMENT_PREFLIGHT_RESULTS.json) adds
`remediation_2026_12_10` and preserves the December 9 entries. The development
evidence is stored under `/private/tmp/drone-qual-dec10`. The archive contains
both campaigns, the clock and sleep traces, signed process exit statuses, ROS
XML, ULogs, native ACK analyses and software test logs. The archive has 373 verified files. Its SHA-256 is
`8071ef9704ac28d0c758a290f99348b802989b6c85a850b67c5f0fbe5125e53a`.

### Release disposition

Autonomous flight, precision landing and Throw Launch
remain blocked. Qualifying this host's clock does not establish native ACK
correlation or the powered adverse recovery envelope. Live mission replay
and a native crash backtrace remain outstanding.

## December 10 clock and ACK follow-up

Branch `codex/development-sitl-clock-ack` starts at
`ba71a7d97dc79273163c311dc59e839a96545558`. This section preserves the earlier
campaigns. The isolated runner and offline proof candidate were published at
`e403fe2db6475ab069bf6530c7b5c3d7848f0f11`.

### Clock qualification

Keep macOS idle sleep inhibited for the duration of the isolated session.
The December 9 large discontinuities remain attributed to host idle sleep
and wake. The separate December 10 sampling gaps were 222.619 ms during
competing builds and 268.614 ms during the serial state-machine ROS test
phase. The latter is bracketed by the safety CTest completion at
14:56:58.926 and state-machine CTest completion at 14:58:55.172 local time.
The workload suite began after that. In both cases wall time and steady time
advanced by nearly the same amount across the gap. The evidence supports
a late guest observation rather than another wall-clock step. The prior
runs did not record enough scheduling evidence to distinguish a runnable
probe delay from virtual CPU descheduling.

The new lab reserves guest CPU 7 for the clock probe and restricts its
workload to CPUs 0–6. It caps the build at three jobs and runs packages
sequentially. The probe confirms its first sample before starting the
workload. Phase timestamps, Linux runqueue observations and cgroup
throttling counters are retained. The experiment kept the original 50 ms
step, 50 ms cumulative offset and 200 ms sampling-gap limits.

The environment was the December 10 ARM64 LinuxKit container and pinned
PX4, Gazebo, ROS, Agent and wheel versions listed above. The campaign
used `--network none`, no device mapping or published port, a read-only
source mount, and the process-lifetime `caffeinate -i` assertion.

| Observation | Duration | Largest wall step | Cumulative offset | Largest sampling gap |
| --- | ---: | ---: | ---: | ---: |
| Guest idle, CPU 7 | 60.037 s | 0.664 ms | 0.636 ms | 58.251 ms |
| Guest full workload, CPU 7 | 556.249 s | 3.776 ms | 3.757 ms | **310.865 ms, failed** |
| Host through full campaign | 618.690 s | 0.423 ms | 2.122 ms | 194.713 ms |
| Short disjoint-CPU probe, no quota | 20.027 s | 1.156 ms | 1.151 ms | 55.310 ms |
| Short disjoint-CPU probe, 0.25 CPU quota | 20.013 s | 0.254 ms | 0.279 ms | 126.194 ms |

The latest guest gap occurred at 15:17:21.440 local time, within ROS
tests. Wall-minus-steady changed by just 1.168 μs. The sampler accumulated
0.430 ms of guest runqueue wait and 9.743 ms of CPU runtime between the
logged observations. The full container had `cpu.max=max 100000` and zero
throttled periods. Its reserved sampler CPU had no child workload.
The host probe had a 194.713 ms gap overlapping the same wall-time
window. Together these observations rule out CFS quota throttling
in the measured run and weigh against contention from the launched
build or ROS workload on the sampler CPU. Host or VM scheduling or timer
delivery remain plausible. The exact mechanism is unresolved.

The short quota comparison pinned the worker and probe to different CPUs
in the same cgroup. The quota case throttled all 203 periods and more
than doubled the maximum sample gap compared with the no-quota case.
The probes characterize scheduling under these conditions. The full
campaign's guest clock remains unqualified.

The [native Linux runbook](phase2d/NATIVE_LINUX_SITL.md) gives the
independent reproduction environment and exact launch flags. No separately
provisioned native Linux simulator was available on this development PC.

### Native ACK correlation

The adapter publishes to the pinned XRCE `vehicle_command` subscription.
PX4 deserializes into uORB using the session offset. Commander generates
the ACK with fresh native HRT and copies the command number and return
address. The outbound serializer applies the current smoothed offset.
That can differ from the offset applied at inbound dispatch. A ROS
callback receipt after dispatch establishes arrival order only. The
native log records ACK generation, while the adapter trace identifies
the software dispatch and ROS receipt. None of those identifiers is
an echoed native request token.
[Commander ACK implementation](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/commander/Commander.cpp#L2859) ·
[XRCE translation](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/uxrce_dds_client/uxrce_dds_client.cpp)

The command topic's `confirmation` field is a retransmission indicator
and is absent from the ACK. The pinned DDS service attaches an XRCE request
identity after selecting a native ACK by command number and HRT
watermark. A delayed ACK generated for an earlier instance of the same
command can satisfy that test. Using the service would therefore leave
the native identity ambiguity open.
[Command service matcher](https://github.com/PX4/PX4-Autopilot/blob/97a3c7f01793e2b0b9e5a30425b8e88e69741f27/src/modules/uxrce_dds_client/vehicle_command_srv.cpp#L50)

The read-only probe brackets the native HRT read using guest realtime and
steady clocks, accounting for the listener's rounding. The Agent epoch
clock uses that same Linux realtime in this build. This gives a pointwise
offset interval under continuous realtime during the query. The compared
filter estimate comes from the last DDS timesync sample. Even a zero DDS
RTT in the native clock domain does not shrink the independent interval
to zero. The interval does not cover an ACK generation event outside
the measured read or bound clock drift between observations.

| Case | Native ACCEPTED time | ROS source minus fence | ROS receipt minus fence | Nearest estimate minus observation |
| --- | ---: | ---: | ---: | ---: |
| Nominal preflight | 26.680 s | −46.229 ms | +7.563 ms | 53.261 ms |
| Operator-abort preflight | 50.380 s | −55.189 ms | +9.188 ms | 64.072 ms |

The closest native DDS time samples reproduce the translated stamps
within 165 μs for nominal and exactly for operator abort. Both actual
rows failed only the existing dispatch-fence predicate. The live ULog
records native ACK generation but does not carry a binding to the
adapter request. The synthetic replay reproduces why an earlier
same-command event is ambiguous even when arrival and timestamps are
valid.

In a separate disarmed simulator session the passive probe retained 75
valid observations of 39 distinct DDS timesync samples. All DDS RTTs
were zero. The independent pointwise offset-interval widths ranged from
5.585 to 22.521 ms, with a median of 19.022 ms. The union of signed
estimate-minus-offset intervals spans −28.615 to +20.584 ms.
One pointwise interval excluded zero. The pointwise results characterize
this disarmed sample set. The operating bound at ACK generation remains
unverified, particularly through simulator slowdown. The first passive
probe attempt failed to load the Agent library. The repeat used the
verified Humble Fast DDS library and kept the original failure log.

The offline prototype requires an independently witnessed native token,
the expected session and writer, and a bounded ACK generation interval
inside the original command window. Missing, duplicate, delayed,
reordered, wrong-source or future evidence cannot rescue a failed
correlation. The prototype cannot send commands and is disconnected
from runtime authorization. The actual topic schema cannot supply its
native token. The deployed correlation gate, timeout and strictly newer
confirming vehicle state requirements stay unchanged.

### Campaign and release disposition

| Scenario | Observed outcome | Qualification |
| --- | --- | --- |
| Nominal | Preflight ACK older than dispatch, abort before release | Failed |
| Unfavorable orientation | Unsupported plan refused before release | Failed for flight |
| Below threshold | Unsupported plan refused before release | Failed for flight |
| Launch timeout | Confirmed preflight, mode, ARM and DISARM. Fresh grounded abort and independent simulator evidence met the scenario criteria | Clock blocked |
| Operator abort | Preflight ACK older than dispatch, abort before the operator step | Failed |

All five cases ended landed and disarmed with fresh vehicle and mission
evidence and clean child shutdown. The two unsupported cases stayed
inside the existing trial admission policy. No scenario earned a
qualification pass.

The full lab reported 155 modern ROS checks passed, all 19 focused
assertion markers, and 52 deterministic checks passed in its staged
snapshot. The final offline suite included the new regressions and
reported 58 simulation tests and 7 retained-evidence replays passed,
with zero failures or skips. The
[fast candidate workflow](https://github.com/hoangv77/drone_project/actions/runs/48649918829)
passed. The trusted-main extended condition was preserved.

The [machine-readable evidence](DEVELOPMENT_PREFLIGHT_RESULTS.json)
adds the new measurements alongside the historical failures. The local archive contains 165 verified evidence files.
Its SHA-256 is `b892d9a6f0f656d8258533b1ff0537de535045932ded97b006b6b94e414b247a`.

Autonomous flight, precision landing and Throw Launch release gates
remain closed. Clock results are scoped to this workload and host.
Native command identity, an ACK-time mapping bound and powered adverse
recovery still require verified evidence.
