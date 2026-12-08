# Prioritized roadmap toward December 18, 2026

Dates are planning targets for software evidence and design review. Production
activation, firmware changes, and physical flight require separate gates.

| Priority and target | Classification | Deliverable or prerequisite |
|---|---|---|
| P0 · December 8–10 | Already implemented | Baseline native/ROS source guards, ACK and newer-state confirmation, passive mission observation, camera/AprilTag/TF/recording and explicit false visual permission. Preserve these baselines and source bindings. |
| P0 · December 8–11 | Requires validation | A qualified clock/readiness investigation with attributable dwell resets, exact dispatch and receipt diagnostics, and independent simulator/native/Agent time observations. Preserve unsuccessful and incomplete runs. |
| P0 · December 8–12 | Blocked by firmware or hardware | Identify installed controller build and airframe support, estimator/home/heading/GNSS status, permitted native mission telemetry and a usable landed/disarmed evidence path. Verify the actual camera, mounting and recorder performance separately. |
| P1 · December 10–14 | Requires validation | Record calibrated camera fixtures with known pose and range. Quantify detection losses, timestamp/dropout behavior, and exact-time TF/pose error. Reuse the offline fixture replay for regression. |
| P1 · December 11–16 | Requires integration | Design a read-only QGroundControl/PX4 mission-progress observation contract for plan identity, waypoint/route completion, return and takeover. Keep native navigation with PX4. |
| P1 · December 12–18 | Requires new implementation | Implement and validate a standalone tracker that emits target pose quality and explicit invalidity. A future stage adapter needs verified acquisition-time data and mission/entry sequencing evidence. |
| P0 release gate · December 18 review target | Requires independent safety review | Review supported airframe/landing interface, manual takeover, degraded-target fallback, release and recovery evidence, GPS/estimator and ground-contact requirements. Any future flight behavior, landing permission, firmware or authority change stays separate and conditional. |

See the [Phase 2D blockers](../phase2d/REMAINING_BLOCKERS.md),
[tracking gaps](TRACKING_GAPS.md), and [landing compatibility](LANDING_COMPATIBILITY.md)
for dependencies.
