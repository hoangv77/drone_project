# Prioritized implementation roadmap

P0 closes blockers to interpreting the hardware. P1 closes passive acceptance or supports offline design. P2 requires an independent safety decision. Existing release/profile stays passive across all current work.

## A. Software work available immediately

| Priority and dependency | Owner | Evidence and uncertainty | Corrective action and acceptance |
| --- | --- | --- | --- |
| P0, parallel with B inventory | Firmware lead | Reported hash is pinned. Board name and TTY rule out the standard H743-AIO definition as the complete build description. | Request vendor artifact, target/label, build flags, serial/output tables, overlays and submodules. Accept a traceable build manifest and matching sanitized interface evidence. Keep binary provenance open if the vendor cannot provide it. |
| P1, independent of hardware | ROS integration owner | Three essential DDS outputs are absent from legacy. Matched schema verification alone cannot establish live delivery. | Extend isolated contract coverage for unknown/stale battery and landed values, no input publishers, GPS writer absence/reappearance, wrong schema rejection and modern ACK replay/address/freshness failure cases. Verify both pinned builds in separate overlays. |
| P1, isolated fixtures | CM5 deployment owner and QA | Activation and controlled restart passed once. No on-target cold boot, reconnect, power-cut or soak evidence. | Exercise startup, UART loss and journal recovery offline, including no-predecessor recovery. Define dwell and loss/recovery limits, run the fixture suite and archive outcomes before operator testing. |
| P1, recorded or synthetic video/TF | Vision and simulation owners | Native precision landing consumes a timed absolute target. No audited legacy DDS target input or qualified camera feed exists. | Design an offline AprilTag path with calibrated camera, explicit family/ID, measurement-time transforms, frame/reference checks and bounded age. Test dropouts, incorrect frames, stale poses and fallback behavior in isolated SITL. Retain failed trials and keep the physical landing veto. |

## B. Hardware student and bench operator

| Priority and dependency | Owner | Evidence and uncertainty | Corrective action and acceptance |
| --- | --- | --- | --- |
| P0, before powered follow-up | Hardware student | HKUST/NxtPX4 lineage likely. Revision, GNSS receiver and connector orientation unconfirmed. | Photograph PCB markings and trace GNSS/ELRS and sensor harnesses with power removed. Accept a revision-matched inventory and connector map, or record GNSS absent. Share only sanitized board and firmware metadata. |
| P0, after revision and harness inventory | Hardware student and bench operator | FC powers up on battery. ESC power, startup and channel mapping are unknown. | Follow the propeller-free checklist through power, continuity and passive observation. Accept measured supply and harness evidence. Hold any output actuation for independent review. [ESC checklist](ESC_BENCH_CHECKLIST.md) |
| P1, after GNSS inventory and safe bench authorization | Hardware student and firmware lead | Driver sees zero bytes. Cause beyond the driver input is unresolved. | If present, verify receiver supply and signal routing first. If absent, specify compatible hardware for review. Record fresh native GPS samples, then typed DDS updates and a qualifying fix. Separately record valid estimator position/altitude, heading and home; unresolved prerequisites stay open. |
| P1, after offline recovery fixtures and operator approval | CM5 owner and operator | Prior restart passed and later units were inactive. Boot policy and physical recovery unverified. | Reconcile enablement and run reviewed cold-boot, UART reconnect, power-cut and sustained-monitoring cases independently. Accept bounded recovery, isolation, fresh transport and passive state throughout each applicable check. [Recovery checklist](COLD_BOOT_CHECKLIST.md) |

## C. Independent safety review

| Priority and dependency | Owner | Evidence and uncertainty | Corrective action and acceptance |
| --- | --- | --- | --- |
| P2, after board provenance and bench checks | Firmware lead and independent reviewer | Modern source offers a board candidate and the required DDS outputs. Exact PCB support, image provenance and rollback are unresolved. | Recommend evaluating a maintained board-supported firmware for future command-capable missions. Compare it with a narrowly scoped vendor DDS backport. Qualify bootloader/board metadata, sensor and timer mappings, resource fit, settings migration and matched generated interfaces on separate hardware. Preserve the legacy image/release and demonstrate rollback before any production proposal. Passive deployment and native code inspection need no immediate migration. |
| P2, after firmware and hardware qualification | Safety reviewer, operator and flight controls owner | No physical ROS command authority, confirmed actuation or autonomous flight evidence. | Review bounded authority and ACK/state correlation, telemetry loss, operator override, native failsafes and launch vetoes. Require independent test approval, staged bench validation and separate flight authorization before any physical mission or RTL trial. |
| P2, after isolated target validation and flight safety review | Vision lead and independent reviewer | Native precision landing exists. Physical target integration is unverified and native throw is absent from the pin. | Review precision landing separately, including target loss and safe fallback. Keep Throw Launch in isolated SITL. A distinct hardware safety case would need measured airframe readiness, release veto and recovery evidence. Firmware availability alone cannot approve either feature. |
