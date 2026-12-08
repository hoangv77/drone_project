# Vision implementation status

| Area | Repository status | Remaining evidence |
|---|---|---|
| Camera input | Implemented as external ROS `Image` and `CameraInfo` subscriptions, exact-time synchronization and optional driver launch. A synthetic test camera exists. | Actual camera driver, hardware, exposure, sample timestamps and target frame baseline. |
| Calibration | Implemented full-frame monocular validation and OpenCV rectification. Supported camera models are plumb bob, rational polynomial and equidistant with their configured coefficient counts. | Characterize deployed intrinsics, lens/focus, resolution, distortion and measured errors. |
| AprilTag detection and identity | AprilTag ROS publishes raw family, ID, center, corners, Hamming and margin. Launch uses 36h11 by default and a placeholder tag size. | Measured target, unique operational identity, scale, viewing envelope and real capture metrics. |
| Pose and frame consistency | Optical-to-tag TF uses image acquisition time. Optional mounting TF uses measured body/camera translation and quaternion and the fixed body-to-optical convention. | Exact-time per-tag pose validity, body-relative error and global frame/clock qualification. |
| Freshness and invalid input | CameraGate rejects missing paired calibration, malformed calibration, stale input and disconnection. Detection validation checks source age, strictly increasing acquisition stamps, the exact calibrated stamp, detector identity, allowed family/IDs and measurement-time body-to-optical TF. The audit keeps identity in integer nanoseconds. | Backward clock/bag seeks, no-data semantics, quality and TF loss under the future consumer. |
| Recording | Optional SQLite bag and JPEG-to-H.264 path, metadata, segmentation/storage limits, interruption handling and ULog attachment. The sample list excludes raw images and uses modern FMU topic names. | Verify profile-specific topics, raw replay dataset configuration and ARM64 I/O/encoder envelope. |
| Tracking | Opt-in validated arrays are a data handoff. Default IDs select no target. | A pose/quality consumer, temporal tracking, covariance, ambiguity, loss and reacquisition. |
| Landing | Mission interfaces reserve a visual stage and SafetyStatus has an explicit permission field. | No qualified tracking-to-PX4 interface or landing controller integration. Visual permission is false. |

At current Unix epochs, double-precision seconds can collapse distinct
ROS timestamps a nanosecond apart. The gate now compares integer acquisition
stamps for calibration membership, age and sequence, so an adjacent frame
cannot borrow an earlier frame's calibration identity. Diagnostics still
report latency in seconds.

[Vision package guide](../../../drone_project/vision/README.md) ·
[Recorded-image results](APRILTAG_TEST_RESULTS.md) · [Tracking gaps](TRACKING_GAPS.md)
