# NxtPX4 V2 stable firmware compatibility migration

Audit date: December 23, 2026. Application base: `04a618a` (fetched main).
Branch: `feature/px4-stable-firmware-compatibility`, isolated worktree.

Select official **PX4 v1.18.0** as the software qualification candidate for
MicoAir NxtPX4 V2 / `HKUST_NXT_DUAL`. The dedicated profile is
`nxt_dual_px4_1_18_passive`. Physical firmware remains unchanged; installation,
flashing, UART changes and physical commands were outside this task. This
selection grants no physical execution or flight authorization.

## Selection and immutable inputs

| Item | Selected value |
| --- | --- |
| Firmware tag / commit | `v1.18.0` / `935addf1d6bec6e955b155494a52e7eb4b750eb3` |
| Target / compiled architecture | `hkust_nxt-dual_default` / `HKUST_NXT_DUAL` |
| Firmware board ID / revision | `1013` / `0` |
| Release artifact | [hkust_nxt-dual_default.px4](https://github.com/PX4/PX4-Autopilot/releases/download/v1.18.0/hkust_nxt-dual_default.px4) |
| Artifact SHA-256 | `b7a834878b467a36051222517ef166ff884f6e34960c44de74c01540f4cb4423` |
| Matching upstream px4_msgs | `v1.18.0` / `df266a085bee25557883dd387efcaee2d837f39c` |
| XRCE client | v2.4.0 / `711aef423edd1820347b866d1e4164832df35d04`; DDS-v3 disabled |
| Retained Agent | v2.4.2 / `57d086216d01ec43121845d385894a25987f8a2c` |
| ROS middleware | Humble, Fast DDS 2.6.x, Fast CDR 1.x |

The downloaded artifact was independently hashed and its package identity
checked offline. Its generic MatekH743-mini package description does not prove
PCB identity: use the target, board sources, board ID, Git hash and digest
together. The [machine-readable contract](../deployment/cm5/nxt_dual_1_18_contract.json)
locks all board files, firmware schemas, DDS mapping and client configuration.

Official evidence: [PX4 release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.18.0),
[board source](https://github.com/PX4/PX4-Autopilot/tree/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/hkust/nxt-dual),
[message source](https://github.com/PX4/px4_msgs/tree/df266a085bee25557883dd387efcaee2d837f39c),
[release DDS compatibility matrix](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/docs/en/middleware/uxrce_dds.md),
[manufacturer manual](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual).

| Candidate | Board and native DDS | Decision / migration cost |
| --- | --- | --- |
| Vendor 1.14.3, `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` | Historical installed identity; exact schema lock; battery/landing/ACK DDS publications absent | Preserve as default rollback profile; inadequate telemetry for flight acceptance |
| Official v1.16.2, `54f0455ffcd755534539a7cf33a09a20bf71d29d` | [Nxt-Dual source](https://github.com/PX4/PX4-Autopilot/tree/v1.16.2/boards/hkust/nxt-dual), native XRCE/MAVLink; board release asset available | Older supported reference; would require a separately audited schema/profile and full qualification |
| Official v1.17.0, `d6f12ad1c4f70ad3230afd7d86e971421e02fef4` | [Nxt-Dual source](https://github.com/PX4/PX4-Autopilot/tree/v1.17.0/boards/hkust/nxt-dual), native XRCE/MAVLink; board release asset available | Fallback only if a demonstrated v1.18 regression warrants migration; no interchangeable ABI assumption |
| Official v1.18.0 | Exact board source and release artifact verified; Humble/Agent 2.4.2 supported with DDS-v3 off | Selected: reuses existing exact stable schemas and passive implementation while adding Nxt-specific board/asset proof |
| Existing modern development SITL | `97a3c7f01793e2b0b9e5a30425b8e88e69741f27` | Separate unchanged `modern_px4`; development evidence cannot qualify the stable release |

This choice rests on verified board support and reusable middleware contracts,
not version ordering alone. The official latest-release metadata identified
v1.18.0; no newer stable patch was selected. The official asset digest for
`hkust_nxt-dual_default.px4` is
`d5dc98bd91b54999aca93252628b1b0518bc8c79a56cb26585220583314f2801` at v1.17.0
and `203106af3966ecdb0037d7412116bf91db2ba29fb0faa0dc1f191db739352805` at v1.16.2.
These comparison releases are not implemented compatibility profiles.
No firmware upgrade is claimed to cure UART faults, ACK clock mapping or any
security issue. [v1.18 release notes](https://docs.px4.io/v1.18/en/releases/1.18)
include security/MAVLink-signing changes requiring configuration review. Current
PX4 security advisories must be reviewed again before an eventual rollout; this
report makes no absence-of-regressions or security-certification claim.

## Historical work reused

`53e0289` implemented modern GNSS handling. `dc49539`, merged before this base,
introduced the exact v1.18 CORVON passive contract, schema checks and mock ROS
tests. `267b594` restored the legacy deployment default. The Nxt profile reuses
that stable message/transport machinery, with distinct board inputs, board ID
and artifact. CORVON identity is never accepted as Nxt identity.

The audit branch `origin/audit/nxtpx4v2-build-verification` (`02b19ed`, `ee26988`)
already documented official Nxt release support and vendor lineage. Its report
can be inspected with:

```bash
git show ee26988:docs/qa/cm5_firmware_audit/NXTPX4V2_BUILD_VERIFICATION.md
```

The reported vendor firmware commit lacks the tracked HKUST board directory.
Immediate child `33bdd21f40d044e2524ea4c522fbf3c2418ea64a` adds it without changing
the locked message/DDS inputs. A local board overlay is a plausible explanation,
not proven build provenance. Preserve the original vendor binary, checksum,
parameters and build records before any future change. The earlier
[rollback report](NXTPX4_FIRMWARE_ROLLBACK_REPORT.md) remains historical evidence.

## DDS and message migration

Schemas are extracted directly from immutable firmware Git objects and compared
with the exact upstream message release. No messages are hand-edited and no
translation node is required. Use a fresh overlay for each profile. Build-time
exact schema checks, installed manifest verification and immutable runtime
profile selection reject mismatches; these establish local consistency, not
the identity of a connected controller.

| Interface | Legacy to selected stable contract |
| --- | --- |
| VehicleStatus | Unversioned topic to `/fmu/out/vehicle_status_v4`; added executor/display/navigation masks, removed older diagnostic fields; active state remains `nav_state` |
| VehicleLocalPosition | Unversioned to `/fmu/out/vehicle_local_position_v1`; height limit/reset/uncertainty fields differ; validity flags remain mandatory |
| SensorGps | `/fmu/out/vehicle_gps_position` remains; integer `lat/lon` degrees × 1e7 become float64 `latitude_deg/longitude_deg`; altitude millimetres become metres |
| VehicleOdometry | `/fmu/out/vehicle_odometry`, explicit version 0; normalized adapter validates odometry instead of fabricating missing attitude |
| FailsafeFlags | `/fmu/out/failsafe_flags`; `primary_geofence_breached` becomes `geofence_breached` |
| BatteryStatus | Newly available `/fmu/out/battery_status_v1`; changed diagnostics/enums and removed legacy fields; invalid readings remain unknown |
| VehicleLandDetected | Newly available `/fmu/out/vehicle_land_detected`, version 0; passive telemetry only |
| VehicleCommandAck | Firmware `/fmu/out/vehicle_command_ack_v1`; target component widens uint8 to uint16; passive adapter creates no ACK subscription |
| VehicleCommand | Version 0, source component widens uint8 to uint16; passive adapter creates no command publisher |
| VehicleGlobalPosition / VehicleAttitude / SensorCombined | Firmware definitions are locked with the complete schema set; no new application subscription or fabricated normalized value |
| OffboardControlMode / TrajectorySetpoint | Exact firmware definitions retained; unused by passive command path; no offboard authority introduced |

Nonzero `MESSAGE_VERSION` produces a wire topic suffix; DDS YAML uses base
names. Topic renaming never translates schemas. Consult the complete declaration
delta in [the Nxt v1.18 delta](../deployment/cm5/nxt_dual_1_18_message_delta.json)
for all 14 audited interfaces; the stable schema set is shared by both board targets.
Enumeration and field checks use the selected source, not retained numeric
assumptions. Telemetry subscriptions retain `rclcpp::SensorDataQoS()`
(best effort); a reliable-only subscriber is not a valid replacement for PX4
sensor telemetry. The existing reliable command publisher belongs to the
separate modern SITL command path and is absent in this passive profile.
No QoS, clock semantics or freshness thresholds were relaxed.
PX4 native timestamps still pass through XRCE time translation; callback receipt
does not substitute for source generation time. Missing, stale, repeated,
out-of-order, future and conflicting-source evidence remains conservative.

The C++ passive flag prevents command endpoint construction even with conflicting
`read_only=false` / `sitl_commands=true` overrides. Safety and mission consumers
keep their normalized ABI and permission checks. `legacy_1_14_passive` remains
the deployment default and always refuses commands. The native DDS architecture
and independent MAVLink Router path are preserved; no MAVROS migration.

## Board and CM4 migration requirements

The selected source enables dual BMI088 IMUs, SPL06 barometer, GPS, external
compass support, PWM/DShot, MAVLink and XRCE-DDS. Source support does not prove
actual sensor health or installed bootloader/PCB revision.

**Output mapping changes:** v1.18 outputs 5–8 use PB1, PB0, PB10 and PB11;
older vendor/v1.16/v1.17 references use PB10, PB11, PB0 and PB1. Preserve and
revalidate output functions, timer/DShot grouping and all actuator assignments
with propulsion isolated before any later authorized motor test. Never blindly
restore the old parameter set across firmware versions.

User-confirmed companion: **CM4 Lite, Waveshare Nano-B, Ubuntu 22.04.5 ARM64,
ROS 2 Humble**, Agent `/opt/drone/agent-v2.4.2`. RAM, boot storage and carrier
revision still need recording. The historical CM5/24.04/LXD recipe remains
separate; native CM4 does not require that container merely because the directory
is named `deployment/cm5`. See [CM4 commands](CM4_STABLE_DEPLOYMENT.md).

PX4 TELEM names, MCU UART/USART instances, CM4 UART numbers and Linux device
names describe different layers. Nxt source maps GPS1/2 to USART1/3 and
TELEM1/2 to USART2/UART4; this does not establish a CM4 GPIO or `/dev/tty*`
mapping. Keep device/baud/domain configurable and one owner per serial link.
Preserve the independent MAVLink Router/QGroundControl configuration and USB
fallback. Physical wiring, pinmux, permissions and UART fault diagnosis remain
pending hardware evidence.

## Validation and remaining gates

Changed implementation paths include `deployment/cm5/schema.py`, the Nxt
contract and 14-interface delta, explicit profile selectors in build/verify/
launch/library code, CMake/passive generated configuration, shared stable
telemetry tests, `tests/test_nxt_profile.py` and the optional stable validation
driver selector. CI now fetches immutable stable firmware and message inputs
for contract tests. Documentation updates cover this report, the CM4 runbook,
project/deployment READMEs, compatibility instructions and agent safety context.

Current execution results are recorded below; incomplete checks must not be
read as passes. Historical reports retain their original scope and failures.

| Check | Status |
| --- | --- |
| Official stable board/artifact/schema audit | PASS: exact immutable contract and independently hashed downloaded artifact |
| Deployment/profile deterministic tests | PASS: 60 passed, 2 skipped; exact Nxt, CORVON, legacy and modern source checks included; [final log](qa/px4_stable/deployment-tests-all-sources.log) |
| Offline simulation tests | PASS: 37 passed, no skips; deterministic safety/verdict coverage, not a firmware flight |
| Vision tests | PASS: 7 passed, 4 skipped; optional ROS integration unavailable |
| `docs/qa/phase2d` tests | BLOCKED: directory absent from fetched main; attempted discovery failed, no unrelated branch imported |
| Clean Humble x86_64 stable schema/consumer build | PASS: all four packages, 8 min 29 s; 261 installed schemas verified |
| Stable passive mock ROS and disconnected launch | PASS: colcon reports 76 tests, zero errors/failures/skips; separate disconnected launch passed with clean child exits; [log](qa/px4_stable/nxt-build-tests-r2.log) |
| Legacy profile regressions | PASS: clean four-package build and 184-schema verification; persistent rebuild of three current consumers against independently verified legacy messages; colcon reports 76 tests with zero errors/failures/skips and a separate passing disconnected launch with clean child exits |
| Selected stable live SITL / firmware DDS discovery / native ACK timing | BLOCKED: no provisioned stable simulator/qualified timing runner; cached simulator is the separate development pin. Passive mock tests do not execute stable PX4 |
| ARM64 build and CM4 systemd/transport acceptance | BLOCKED: no target ARM64 environment used in this development-PC task |
| UART/sensor/motor/flight | NOT RUN: pending separately authorized hardware verification |

The standalone deployment suite skipped passive ROS and target systemd; passive
ROS is exercised separately by the matching-profile runs. Optional vision ROS
tests were not enabled. CMake reported unused profile/catkin variables in
non-consuming packages; no changed-code compiler warnings were reported.
These WSL runs establish scoped software behavior, not qualified native timing.

Initial validation orchestration attempts **failed**, and their original logs
are retained: the first stable invocation expanded a cache path incorrectly;
the first legacy wrapper enabled Bash `nounset` while sourcing the overlay.
Both temporary build trees subsequently disappeared for an undetermined reason;
no cleanup was performed by this task. Stable completion is recorded in its
preserved log, but its temporary XML/build tree is unavailable. Legacy tests
completed using persistent storage and independently hash-verified cached message
definitions. Failed attempts are not reported as passing executions.

Original logs, legacy XML and hashes are in [the evidence directory](qa/px4_stable/README.md);
[results.json](qa/px4_stable/results.json) records statuses and implementation
working-tree hashes before Git newline normalization. CI has been updated but
has not been executed by this local task.

Deployment suite skips were disconnected passive ROS (run separately below
when the build completes), modern firmware-source preparation and real systemd
user-manager integration. A skipped test is not counted as passing. All unit
results are local; applicable CI/release qualification is still required.

The newer P0 work exists on independent branches and is not merged here.
`origin/codex/p0-clock-ack-recovery-remediation:docs/qa/P0_CHECKPOINT.md` records
legacy passive safety-monitor SIGSEGV during conflicting-writer shutdown with
no established root cause. The lifecycle branch remains independently owned.
`origin/codex/p0-native-clock-ack-validation:docs/qa/P0_NATIVE_CLOCK_ACK_REPORT.md`
records missing native Ubuntu infrastructure, an unestablished native-to-Agent
event-time bound and unresolved operational ACK identity. Short workload coverage
is not clock qualification. Phase 2C startup failures, Gazebo SIGABRT, provisional
physics and measured recovery-envelope requirements remain visible. Existing
[release gates](qa/phase8_5/RELEASE_GATES.md) stay closed.

## Manual sequence and rollback

1. Preserve original firmware/artifact checksum, full parameters, bootloader/PCB
   identification, active companion release, environment and service state.
2. Review stable release changes, the output reorder, sensor configuration and
   rollback availability on matching spare hardware. No flash is authorized here.
3. After a separately authorized manual flash, independently read `ver all`
   and match the artifact and board. Keep propulsion and controller transport
   disconnected while preparing the companion software.
4. Follow the explicit read-only versus modifying commands in
   [CM4 deployment](CM4_STABLE_DEPLOYMENT.md). Retain Agent 2.4.2; missing build
   provenance is a blocker, not permission to fabricate a record.
5. Qualify passive telemetry, sensor identities, serial reconnect, cold boot,
   conflicting writers, service shutdown and power-loss rollback before any
   expansion. Observe zero `/fmu/in/` publishers. UART repair is a separate task.

Rollback must pair the preserved vendor firmware/parameters with a verified
`legacy_1_14_passive` companion release. Stop/disable units, disconnect transport,
restore the saved environment, verify the legacy release, then activate it with
the existing updater. Firmware restoration is manual and separately authorized.
Do not activate a legacy ABI against a still-connected stable controller.
The updater retains its journaled recovery and previous releases; preserve failed
evidence and original logs. Exact commands are in the CM4 guide.
