# Development preflight SITL report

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
