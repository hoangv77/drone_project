# Preflight root cause — recorded before correction

Base: `d358f21`; investigation branch: `codex/phase2b-px4-preflight`.
Native modern SITL firmware: `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`.
The native source tree is clean and ULog `ver_sw` matches that revision.

## Confirmed cause

The scenario runner starts at the first apparent readiness window, before native
automatic barometer/GNSS calibration and height fusion have settled. This is a
startup fixture race, not a rejected RUN_PREARM_CHECKS command. PX4 correctly
rejects progression while its height innovation check fails.

All five Phase 2A campaign5 ULogs show raw `sensor_baro.pressure` remaining near
101310 Pa. Between native time 10 and 11 seconds, `vehicle_air_data.calibration_count`
changes from 0 to 1 and calibrated barometric altitude changes from approximately
the release height to approximately 488 m plus that height. GNSS already reports
the world's 488 m MSL datum. The raw pressure does not undergo this jump.
`evidence/height-analysis.json` preserves the samples for every trial.

The pinned `VehicleAirData::BaroGNSSAltitudeOffset()` waits for acceptable GNSS
vertical accuracy and two 2-second stable windows, computes a pressure offset,
and saves barometer calibration. Gazebo's pressure sensor uses world Z with a
default reference altitude of zero, whereas the copied world sets GNSS elevation
to 488 m. Native automatic calibration aligns these datums. It is not a physical
488 m motion or a WSL clock step.

The calibration causes temporarily large barometer innovations. In campaign5,
`estimator_status.pre_flt_fail_innov_height` becomes true at approximately
11.7–12.2 s. The extended unchanged-stack probe reproduces this at 11.5 s and
shows native recovery near 16.5 s without a parameter or command change.
The probe remains on the pedestal and never requests release.

## Native causal chain

* `src/modules/sensors/vehicle_air_data/VehicleAirData.cpp`,
  `VehicleAirData::BaroGNSSAltitudeOffset`: automatic pressure-offset calibration.
* `src/modules/ekf2/EKF/aid_sources/barometer/baro_height_control.cpp`,
  `Ekf::controlBaroHeightFusion`: native barometer reset/fusion and rejection.
* `src/modules/ekf2/EKF/ekf_helper.cpp`,
  `Ekf::getVerticalPositionInnovationTestRatio`: combined active height-source ratio.
* `src/modules/ekf2/EKF2.cpp`, `EKF2::PublishStatus`: ratio > 0.5 sets the height
  preflight failure. During the reproduced interval the combined ratio is ~1.00.
* `src/modules/commander/HealthAndArmingChecks/checks/estimatorCheck.cpp`,
  `EstimatorChecks::checkEstimatorStatus`: emits “Height estimate not stable” and
  clears arming permission for modes requiring the estimate, including LOITER.
* `src/modules/commander/Commander.cpp`, `Commander::Run`: its 10 Hz health update
  writes `pre_flight_checks_pass = canArm(nav_state)`. `handle_command` accepts
  RUN_PREARM_CHECKS as a request to run/report checks; ACCEPTED does not mean all
  checks passed. Its forced report can precede the next failing health update.
* Repository `drone_project/simulation/tools/run_scenario.py`, `main`: first-ready
  startup and immediate start request race this later native health transition.

Decoded event masks in `evidence/retained-preflight-masks.json` show LOITER still
allowed at the forced report. “No valid mission” and “No offboard signal” affect
other modes and are not the LOITER refusal. `native-timeline.json` then observes
the changed health mask and native height failure. Attitude/local/global position
validity remains good; no native estimator filter fault is present in that trace.

## Minimum correction proposed before implementation

Require continuously healthy, fresh, post-mode LOITER readiness for ten seconds in
the modern SITL scenario runner, restarting the dwell on any failure or telemetry
gap. This spans the observed first-ready/calibration race, gives the native EKF
time to converge, and still requires the ordinary guarded preflight command plus
post-command telemetry. A dwell is qualification, not a guarantee that future
checks cannot fail. The existing guards remain authoritative and fail closed.
Bound the wait and preserve failed trials.

Do not change firmware, model mass/propulsion/sensors, world elevation, native
calibration, health checks, freshness limits, or physical flight permissions.
No recovery-policy correction is justified by this preflight finding alone.

## Sources and limits

Primary evidence: the five retained campaign5 ULogs and a fresh unchanged-stack
native probe, with reproducible read-only decoder `analyze_height.py`.
Native source is the pinned local PX4 checkout. Gazebo implementation was checked
against [AirPressure system 8.15.0](https://github.com/gazebosim/gz-sim/blob/gz-sim8_8.15.0/src/systems/air_pressure/AirPressure.cc)
and [AirPressureSensor 8.2.2](https://github.com/gazebosim/gz-sensors/blob/gz-sensors8_8.2.2/src/AirPressureSensor.cc).
The sensor implementation adds its reference altitude to world Z; the system
does not set that reference to world spherical elevation.
Whether another startup defect appears after this race is removed remains unverified.
