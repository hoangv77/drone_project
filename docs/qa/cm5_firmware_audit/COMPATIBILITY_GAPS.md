# Compatibility gaps

## GPS path and fault boundary

1. `Tools/serial/generate_config.py` assigns port index 201 to GPS1 and auto baud by default. `src/drivers/gps/module.yaml` generates the primary GPS startup command with the board-selected device and baud parameter, with optional secondary arguments. `ROMFS/px4fmu_common/init.d/rcS` sources the generated `rc.serial`. The reported `GPS_2_CONFIG=0` leaves the second instance disabled.
2. In `src/drivers/gps/gps.cpp`, protocol 1 selects UBX. Configured baud 0 requests autodetection, and the reported baud of 0 with NOT OK and 0 B/s provides no evidence of a successful baud or protocol lock. The observed running driver on `/dev/ttyS0` matches the documented Nxt-Dual GPS1 UART1 mapping (PA9/PA10), while the pinned H743-AIO build selects `/dev/ttyS2` for GPS1. A TTY name depends on the built board configuration. Verify the specific PCB and actual built mapping before drawing conclusions about the attached connector.
3. The GPS driver publishes native `sensor_gps` after receiving reports. `src/modules/sensors/vehicle_gps_position/VehicleGPSPosition.cpp` subscribes to `sensor_gps` instances and publishes selected/blended `vehicle_gps_position` as `sensor_gps_s` when it has new output. The latter can be advertised without data. `src/modules/uxrce_dds_client/dds_topics.yaml` exports that uORB topic as `SensorGps`, and `dds_topics.h.em` creates the writer on a uORB update. A subscriber can therefore exist without a writer when the producer has no sample.
4. The captured failure is loss or absence of GPS input at the PX4 driver. The underlying cause remains unknown. The ELRS module cannot supply GNSS data. First inventory a dedicated receiver and identify its model, port, power, common ground, UART signal direction/levels and protocol from the revision-specific diagrams. Record native samples before debugging DDS. A healthy native stream without a DDS writer would reopen the DDS investigation. A typed stream without an adequate fix or fresh valid estimator solution still fails navigation acceptance. `src/modules/ekf2/EKF2.cpp` consumes the selected GPS topic and `EKF/gps_checks.cpp` applies GNSS quality checks. The NxtPX4v2 manual specifies an external compass path because that revision lacks an onboard magnetometer. Confirm the actual revision and heading source.

[Pinned GPS driver](https://github.com/Minderring/PX4-Autopilot/tree/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c/src/drivers/gps) · [MicoAir UART pinout](https://micoair.com/en/docs/flight-controller/nxtpx4/nxtpx4v2-flight-controller-manual) · [Sanitized evidence](evidence/2026-12-08.md)

## Open issues

| Issue | Confirmed evidence and root cause | Uncertainty and next action |
| --- | --- | --- |
| Board provenance | H743-AIO board name and GPS1 TTY conflict with observed binary. Upstream HKUST source aligns with both observations. | Identify the PCB revision and reconcile the vendor build inputs, label and artifact. |
| GNSS and estimator | Zero input, no uORB samples, no ROS writer. ELRS identification removes the only suspected GNSS device from the inventory. | Establish whether a GNSS receiver exists. Then qualify native input, fix, estimator validity, heading and home before considering mission behavior. |
| ESC power and outputs | DShot300 selected and both candidate source targets support DShot. No startup tones observed and input voltage unmeasured. | Verify mounting, supply and the two connector pinouts. Physical signal, motor order and direction remain pending. |
| Missing DDS interfaces | Pinned map omits battery, landed-state and command ACK outputs and has no landing-target input. | Retain unknown battery and landed state. Review a separate matched transport and profile for future command or vision integration. |
| Reliability | Earlier isolated activation/restart succeeded. Later snapshot inactive. No verified rollback predecessor recorded. | Reconcile startup policy and preserve evidence through staged boot, reconnect, recovery and soak checks. |
| Mission and Throw Launch | Native navigation code is present in the pin and native throw implementation is absent. Physical commands are disabled. | Qualify navigation and landing independently. Leave throw research in isolated SITL pending a separate safety case. |

[Owners, dependencies and acceptance tests](NEXT_STEPS.md) · [ESC validation](ESC_BENCH_CHECKLIST.md)

## Companion interface mapping for the reported pin

These are the exports in the hash-checked vendor DDS map, with runtime status
limited to the captured sessions. Firmware identity on the controller is
reported by its console. See the [binary provenance gap](REPORT.md).

| Native source | Legacy DDS output and type | Use and evidence |
| --- | --- | --- |
| `vehicle_status` | `/fmu/out/vehicle_status` · `VehicleStatus` | Normalized active navigation/arming state. Typed and advancing in the recorded Phase 7B bench session. |
| `vehicle_attitude`, `sensor_combined` | `/fmu/out/vehicle_attitude` · `VehicleAttitude`, `/fmu/out/sensor_combined` · `SensorCombined` | Direct transport evidence in that session. |
| `vehicle_local_position`, `vehicle_odometry` | `/fmu/out/vehicle_local_position` · `VehicleLocalPosition`, `/fmu/out/vehicle_odometry` · `VehicleOdometry` | Local position was typed and advancing. Fresh odometry and usable estimator XY remain open. |
| `sensor_gps` → `vehicle_gps_position` | `/fmu/out/vehicle_gps_position` · `SensorGps` | Enabled in the source map. The observed driver had zero input and produced no native samples. |
| `failsafe_flags` | `/fmu/out/failsafe_flags` · `FailsafeFlags` | Export defined. Sustained freshness remains open. |
| Battery state, land-detected state, command ACK, mission result | No outputs for these four in the pinned map | Legacy battery/landed telemetry remains unknown. Native mission progress needs a separately verified source. |
| `landing_target_pose` | No DDS input mapping | Companion tracker has no path to native precision landing in this profile. |

The legacy map SHA-256 is
`80d9694d11a3ea1961e112b7ec1540d24dab07c0473a8a56c398d5fd12437e96`,
matching [legacy_contract.json](../../../deployment/cm5/legacy_contract.json).
Mapping a native message or having its generated type installed alone gives
no evidence of a writer, fresh data or flight authority.
[Compatibility profiles](../../../deployment/cm5/COMPATIBILITY.md)
