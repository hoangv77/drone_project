# CORVON H743 V2 PX4 compatibility baseline

Audit: 2026-12-16 America/Chicago (2026-12-17 UTC).
Application base: `origin/main` at `ab99c44`; branch:
`feature/h743-px4-compatibility`. Existing dirty checkouts and development
branches were preserved. No hardware, flashing, service activation or flight
commands were used. Physical board identity remains **unconfirmed**.

## Baseline decision and upstream evidence

Select official **PX4 v1.18.0** for a conditional CORVON **743v2** software
baseline. GitHub's latest-release API and release page identify it as the latest
stable release, published 2026-11-24. The release contains the board target and
firmware asset. This establishes upstream support for that exact named board;
the description “H743 V2” alone cannot establish that the replacement is this
board. [Official release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.18.0),
[latest release metadata](https://api.github.com/repos/PX4/PX4-Autopilot/releases/latest).

| Component | Reviewed pin / compatibility requirement | Verification |
| --- | --- | --- |
| PX4 | `935addf1d6bec6e955b155494a52e7eb4b750eb3` | Peeled `v1.18.0` tag, Git object and downloaded firmware metadata agree |
| Build target | `corvon_743v2_default`, board ID `1229`, firmware board revision `0` | Pinned default configuration, firmware prototype and release asset agree |
| Firmware | `corvon_743v2_default.px4` | Downloaded and checksum/JSON identity checked offline |
| Firmware SHA-256 | `b8c59953abcec286916d6e8bf4e287c9bc5bff610482cfc5e4fc74fe60ce9ab5` | Matches GitHub release-asset digest |
| px4_msgs | `df266a085bee25557883dd387efcaee2d837f39c` (`v1.18.0`) | All 260 messages and one service match firmware-derived schemas byte-for-byte |
| PX4 DDS implementation | `uxrce_dds_client`, enabled in board default | DDS v3 configuration defaults to `n`; v2 client selected |
| Client | PX4/Micro-XRCE-DDS-Client `711aef423edd1820347b866d1e4164832df35d04` | Exact firmware gitlink; client identifies as 2.4.0 |
| Agent | v2.4.2, `57d086216d01ec43121845d385894a25987f8a2c` | Official tag/source; existing installer already uses this exact pin |
| ROS / OS | Humble / Ubuntu 22.04; ARM64 supported upstream | Local execution is WSL x86_64; CM5/LXD acceptance remains unexecuted |
| DDS libraries | Fast DDS 2.6.x / Fast CDR 1.x, from Humble | Local packages: `2.6.12-1jammy.20260723.233918` / `1.0.29-1jammy.20260226.010952` |

Pinned source references:

- [Board configuration](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/corvon/743v2/default.px4board),
  [firmware prototype](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/corvon/743v2/firmware.prototype),
  [board guide at the release commit](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/docs/en/flight_controller/corvon_743v2.md).
- [Message release](https://github.com/PX4/px4_msgs/releases/tag/v1.18.0),
  [message source](https://github.com/PX4/px4_msgs/tree/df266a085bee25557883dd387efcaee2d837f39c),
  [firmware DDS mapping](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/src/modules/uxrce_dds_client/dds_topics.yaml).
- [DDS selection and compatibility matrix at the release commit](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/docs/en/middleware/uxrce_dds.md),
  [client Kconfig](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/src/modules/uxrce_dds_client/Kconfig),
  [client gitlink](https://github.com/PX4/PX4-Autopilot/tree/935addf1d6bec6e955b155494a52e7eb4b750eb3/src/modules/uxrce_dds_client/Micro-XRCE-DDS-Client).
- [Agent build options at the pin](https://github.com/eProsima/Micro-XRCE-DDS-Agent/blob/57d086216d01ec43121845d385894a25987f8a2c/CMakeLists.txt),
  [Humble DDS dependencies](https://github.com/ros2/ros2/blob/humble/ros2.repos),
  [Humble Jammy/ARM64 installation support](https://github.com/ros2/ros2_documentation/blob/humble/source/Installation/Ubuntu-Install-Debs.rst).

The release-version DDS table explicitly pairs **Humble / 2.6.x / Agent 2.4.2 /
DDS-v3 unset**. Generic Agent instructions for other ROS distributions do not
override this row. Standalone Agent superbuild defaults can pull a different
Fast DDS series; retain `UAGENT_SUPERBUILD=OFF`, system Fast DDS/Fast CDR and
`CMAKE_PREFIX_PATH=/opt/ros/humble`. Agent 2.4.3 is outside this exact reviewed
profile; rejecting it is a reproducibility decision, not a claim that every
2.4.3 configuration is technically incompatible. DDS v3/Agent 3 is rejected.

## Supported peripherals and unresolved identity

The pinned board enables ICM42688P and BMI088 IMU drivers, BMP581 barometer,
IST8310 compass, GPS, external magnetometer/airspeed drivers, analog battery
monitoring, PWM, DShot, CAN/UAVCAN and MSP OSD. Serial assignments include
GPS1 `/dev/ttyS2`, TELEM1 `/dev/ttyS0`, TELEM2 `/dev/ttyS3`, auxiliary TEL3
`/dev/ttyS4`, RC `/dev/ttyS5`, UART7 `/dev/ttyS6`, and Bluetooth TEL4
`/dev/ttyS7`. Ethernet is disabled. Twelve outputs are described upstream;
M1–M10 support DShot and M11/M12 use standard PWM. These are source capabilities,
not measurements of the unavailable drone. See the pinned board source above.

The release also publishes a bootloader and SPDX SBOM for this board. Their
availability was inspected; no bootloader was loaded. Other H743 products,
including `corvon_743v1`, Matek, SEQURE and `x-mav_ap-h743v2`, are separate
targets and cannot be selected from the processor name alone.

The upstream board defaults set `CBRK_SUPPLY_CHK=894281` because the board lacks
the expected 5V rail sensing. Preserve that upstream fact in the audit; do not
treat it as acceptable power/failsafe qualification. Battery scaling defaults
are 21.2 and 40 A/V and require measured verification against the actual ESC.
No parameters or safety gates were changed here.
[Pinned board defaults](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/corvon/743v2/init/rc.board_defaults).

## Profiles and DDS migration

| Contract | Legacy rollback | Existing modern SITL | New conditional H743 baseline |
| --- | --- | --- | --- |
| Selector | `legacy_1_14_passive` | `modern_px4` | `h743_v2_px4_1_18_passive` |
| Firmware | Vendor `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` | Audited `97a3c7f01793e2b0b9e5a30425b8e88e69741f27` | Official stable `935addf1d6bec6e955b155494a52e7eb4b750eb3` |
| Generated schemas | 184 messages | 271 messages + one service | 260 messages + one service |
| Status / local position | Unversioned | `_v4` / `_v1` | `_v4` / `_v1` |
| Battery / landing / ACK | Unavailable | `_v1` / unversioned / `_v1` | Firmware provides all; passive adapter uses battery and landing only |
| Commands | Always disabled | Existing explicit isolated SITL opt-in | Always disabled, including override attempts |
| Deployment | Historical passive rollback | Existing passive launch interlocks | New passive build/runtime selector; identity remains unconfirmed |

DDS YAML contains base topic names; nonzero `MESSAGE_VERSION` adds the wire
suffix. The H743 contract validates status v4, local position v1, battery v1,
ACK v1, and odometry/landing v0. FailsafeFlags and SensorGps have no explicit
version constant and retain unversioned topics. Absence of a version is not
proof of schema compatibility: exact hashes and typed fields are required.
The generated manifest retains the full mapping hash and required topic/types.

The [machine-readable field/constant delta](deployment/cm5/h743_v2_1_18_message_delta.json)
compares all declarations in the nine adapter-related message definitions at
the two pinned commits. It does not infer semantic renames from matching types.
Regenerate it with `schema.py message-delta LEGACY_STAGED CURRENT_STAGED OUTPUT`;
both staged directories must pass their exact schema digest pins first.
Key migration points:

- `SensorGps.lat/lon` integer degrees × 1e7 become `latitude_deg/longitude_deg`
  float64 degrees; integer millimetre altitude fields are replaced by float64
  metre fields. The existing modern GPS adapter already handles this schema.
- `FailsafeFlags.primary_geofence_breached` becomes `geofence_breached`;
  accuracy and native failure diagnostics also differ. Existing modern mapping
  is reused without weakening freshness or identity checks.
- `VehicleCommandAck.target_component` and `VehicleCommand.source_component`
  widen from uint8 to uint16; ACK queue length and constants differ. H743
  command construction/ACK subscription remain disabled.
- `VehicleStatus` adds executor/display/offboard/navigation masks and removes
  the old failure-detector/avoidance fields. The adapter's required fields and
  navigation constants validate against the release; no normalized ROS ABI change.
- Local position replaces `hagl_max` with separate horizontal/vertical limits
  and adds heading/range uncertainty/reset fields. Battery removes filtered,
  energy/design/serial/custom-fault fields and adds estimator diagnostics.
- Odometry and landing fields are unchanged in this comparison, but now carry
  explicit v0 constants. VehicleCommand v0 adds `SAFETY_SAFE=0` and
  `SAFETY_DANGEROUS=1`; do not carry safety-switch assumptions from other releases.

Use a separate overlay for each profile; never mix generated message ABIs.
The existing architecture, normalized state interface and legacy contract are
preserved. Modern H743 battery/landing telemetry is independent of command
authority. An immutable compiled passive flag prevents constructing the command
publisher, command timer or ACK subscription even with conflicting overrides.

## Implementation and reproducibility

The [versioned JSON contract](deployment/cm5/h743_v2_1_18_contract.json) pins
firmware/message/DDS identities, official asset digest and all archived schema,
DDS and selected board/client configuration inputs. Existing `schema.py`,
generator, `build.sh`, verification, environment selector and onboard launch
are extended. Rewritten manifests cannot redefine reviewed pins. Production
and direct colcon H743 builds reject incompatible installed message schemas.
Production build, verification and runtime check the Agent binary hash/provenance and
Humble DDS library locations. Old Agent prefixes without new build provenance
fail closed for H743 and remain available to historical profiles.

Changed files: root report and ignore rule; CM5 contract/delta, schema/build/
install/run/verify/lib/health/config/launch and tests; adapter CMake/template/
telemetry subscription guards and H743 DDS test; safety test registration;
compatibility documentation and agent file map. Evidence is under
`docs/qa/h743_compatibility/`. No development branches were merged.

Exact upstream discovery commands (PowerShell, isolated worktree):

```powershell
git fetch origin --prune
git worktree add -b feature/h743-px4-compatibility C:/Users/hoang/.codex/worktrees/h743-px4-compatibility/drone_project origin/main
git clone --depth 1 --branch v1.18.0 --no-checkout https://github.com/PX4/PX4-Autopilot.git .h743-validation/PX4-Autopilot
git clone --depth 1 --branch v1.18.0 https://github.com/PX4/px4_msgs.git .h743-validation/px4_msgs
git ls-remote https://github.com/PX4/PX4-Autopilot.git refs/tags/v1.18.0 'refs/tags/v1.18.0^{}'
git ls-remote https://github.com/PX4/px4_msgs.git refs/tags/v1.18.0 'refs/tags/v1.18.0^{}'
git ls-remote https://github.com/eProsima/Micro-XRCE-DDS-Agent.git refs/tags/v2.4.2 'refs/tags/v2.4.2^{}'
Invoke-RestMethod https://api.github.com/repos/PX4/PX4-Autopilot/releases/latest
Invoke-WebRequest https://github.com/PX4/PX4-Autopilot/releases/download/v1.18.0/corvon_743v2_default.px4 -OutFile .h743-validation/corvon_743v2_default.px4
```

Exact Linux checks from the isolated repository (invoked through WSL):

```bash
export PX4_H743_SOURCE=$PWD/.h743-validation/PX4-Autopilot
export PX4_H743_MSGS_SOURCE=$PWD/.h743-validation/px4_msgs
export PX4_LEGACY_SOURCE=/mnt/c/dev/drone_project/.phase6/compat-validation/vendor-firmware
export PX4_MODERN_SOURCE=/home/hoang/PX4-Autopilot
export PX4_MODERN_COMMIT=97a3c7f01793e2b0b9e5a30425b8e88e69741f27
python3 -m unittest discover -s deployment/cm5/tests -p test_h743_profile.py -v
python3 -m unittest discover -s deployment/cm5/tests -v
python3 deployment/cm5/schema.py check-firmware-asset .h743-validation/corvon_743v2_default.px4 --profile h743_v2_px4_1_18_passive
bash deployment/cm5/tests/validate_h743.sh /tmp/h743-compat-20261217 "$PX4_H743_SOURCE" "$PX4_H743_MSGS_SOURCE"
for file in deployment/cm5/{build,verify,lib,run,install}.sh deployment/cm5/tests/validate_h743.sh; do bash -n "$file"; done
git diff --check
```

## Results and integration handoff

| Executed check | Result |
| --- | --- |
| Real-source H743 unit suite | 12 passed; no skips |
| CM5 deployment/schema suite, with all three firmware sources | 47 passed, two skipped (49 total); disconnected ROS case was then executed separately; systemd user-manager case remains unexecuted |
| Official firmware asset | Checksum, board ID and release commit passed offline |
| H743 Humble overlay | Four packages built: px4_msgs, adapter, safety monitor, mission manager; 261 installed schemas verified |
| Selected H743 ROS regressions | 76 checks, zero errors/failures/skips: raw telemetry/passive refusal, normalized safety policy and mission core/node |
| Disconnected onboard launch | One passed; command services refuse, mission stays passive, no FMU input publishers |
| Fresh legacy adapter build / existing DDS regressions | Four checks, zero errors/failures/skips; reused hash-verified legacy schema overlay |
| Fresh modern adapter build / existing DDS regressions | 46 checks, zero errors/failures/skips; reused hash-verified modern schema overlay |
| Shell syntax / patch whitespace | Passed |

[Retained evidence](docs/qa/h743_compatibility/README.md) contains command drivers,
test XML, source hashes and release metadata. Raw logs/output trees:
`/tmp/h743-compat-20261217` and `/tmp/h743-rollback-20261217` in WSL; `/tmp` is
ephemeral, so review the committed evidence independently of those directories.
The rollback driver is retained verbatim in the evidence directory and uses
fresh output directories without changing cached underlays. These executions
are scoped adapter regressions, not fresh full consumer validation of rollback
profiles. The fresh H743 build includes all three autonomy packages.

The build emitted unused-CMake-variable warnings for the message and mission
packages, which do not consume the adapter profile selector. Adapter selection
and installed schema verification passed. The isolated rollback adapter builds
also emitted the expected underlay-override warning; only the new adapter and
its tests were run over each verified message underlay.

Transport rejection/host-library cases are automated **mocks**; no new production
Agent prefix was installed or certified. The cached v2.4.2 Agent source identity
was inspected, and the version matrix/source/build flags were verified. The
installer's new provenance path was syntax-checked; an ARM64 install and live
client/Agent handshake remain unexecuted. Do not manufacture provenance for an
older installed binary. There are no failing executed compatibility checks.

Not executed: CM5 ARM64/LXD build/boot/services, physical DDS/serial transport,
controller identity, wiring, calibration, motor tests, hardware failsafes or
flight. No LXD executable is available in this WSL environment. A full board
firmware rebuild was not required to inspect the upstream release artifact and
its exact schema source; it is not claimed as passed. No new SITL flight
campaign was run: this profile has no command authority and the change is
covered by source/schema checks and isolated DDS mocks. Prior Phase 2C clock
mapping and recovery acceptance limitations remain unresolved.

Recommended integration order: review and integrate this additive baseline
first; align separate H743 SITL work with these firmware/message/Agent pins and
its own command/safety acceptance; qualify the ARM64 container and new Agent
provenance; then arrange an explicitly authorized hardware identity/wiring/
power/peripheral/transport audit. Board markings/revision, bootloader board ID,
actual sensor population, ESC protocol/pin order/telemetry/current scaling,
power rails, UART voltage/ownership and native power-check behavior must be
confirmed before any hardware activation or flight approval.
