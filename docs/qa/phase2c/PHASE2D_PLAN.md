# Justified next work

1. **Clock mapping and command identity.** Review the pinned native/Agent time
   boundary under simulator slowdowns. Establish bounded mapping uncertainty or
   a native request correlation mechanism before modifying dispatch/replay rules.
   Include 80–100 ms shifts, offset recovery, old/late ACKs, previous transactions,
   accepted/no-mode and future samples. Keep physical firmware passive.
2. **A physically observable angular fixture.** Replace the orientation teleport
   in a separately reviewed experiment with a held initial attitude before EKF
   alignment or a measured finite angular push. Preserve original failed data and
   the old fixture as a labeled regression; do not tune propulsion/inertia to pass.
   Only independently qualified conditions can enlarge armed-plan admission.
3. **Measured envelope and feasible recovery.** Obtain aircraft mass/inertia,
   thrust/lag, deployed geometry and latch evidence. Measure height/velocity/rate
   margins and estimator observability. Demonstrate earliest *onboard-observable*
   failure cues and reachable LAND/other recovery, not just ACK or mode entry.
4. **Contact and rotor calibration.** Confirm backend contact-force frames,
   contact-sampling coverage and actual solver impulse availability. Separate
   scalar force-time exposure from calibrated net impulse. Gazebo motor-model
   joint velocity uses a slowdown factor; it is not hardware rotor RPM/thrust.
5. **Permanent uncertainty reconciliation.** ARM reply loss now has an executed
   fail-closed regression through FAULT. Design any operator-assisted resolution
   with transaction/state evidence; do not add automatic reset/retry/disarm.

Do not run a broad Cartesian flight sweep before these boundaries are qualified.
The current 35-row matrix is software admission coverage, not 35 powered trials.
Use focused regressions and new, clock-qualified evidence for changed behavior;
retain the failing legacy safety verdicts and explicit unsupported refusals.
