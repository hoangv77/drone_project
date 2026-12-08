# Compatibility gaps

| Gap | Impact and review decision |
| --- | --- |
| Exact board and binary provenance | Record only architecture/target, version and Git hash from the controller console. Omit serial number, UUID and private connection details. The H743-AIO config supports a source-level assessment conditional on the installed target. |
| Native throw absent | Full mission requirements cannot be met on this pin. Keep modern throw and recovery work in SITL. A different physical firmware baseline requires an independent engineering decision. |
| GPS absent and estimator readiness unresolved | Ask the hardware student whether a dedicated receiver is installed. Prior reports describe no native GPS samples and the DDS writer was absent. Defer GPS software/configuration work pending inventory. Global position, home and mode prerequisites remain unverified. |
| Missing DDS ACK, battery and landing outputs | Retain unknown states and passive authorization. Any future active-profile proposal must review end-to-end telemetry, confirmation and failsafe contracts on matched firmware. |
| Precision-landing integration | Analyze target source, timing, frame alignment and estimator observability using recordings or isolated simulation. Native code does not establish a suitable camera, target feed or ROS compatibility. |
| Current service state and cold boot | Managed units are inactive/disabled with verified selection on disk. No current fresh telemetry or restart reliability result. Operator ownership and boot enablement must be reviewed before scheduling a cold boot. |
