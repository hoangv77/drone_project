# Prioritized implementation roadmap

P0 closes blockers to interpreting the hardware. P1 closes passive acceptance or supports offline design. P2 requires an independent safety decision. Existing release/profile stays passive across all current work.

## A. Five software priorities

1. Obtain the original vendor NxtPX4v2 1.14.3 package, digest and build
   manifest. Reconcile the reported parent with the public Nxt-Dual child
   and establish bootloader and rollback provenance.
   [Build verification](NXTPX4V2_BUILD_VERIFICATION.md)
2. Develop receive-only MAVLink mission observation with existing telemetry
   logs. Replay missing, stale and reordered progress and require trusted
   plan/session binding. Keep ambiguous completion and return cause unknown.
   [Observer contract](../vision_navigation_audit/NATIVE_MISSION_PROGRESS_CONTRACT.md)
3. Extend isolated legacy fixtures for unknown battery and landed state,
   zero input writers, missing and reappearing GPS writers, schema mismatch,
   and CM5 startup and recovery. Define freshness and recovery thresholds
   before separately authorized lifecycle checks.
4. Qualify v1.18.0 Nxt-Dual as an isolated passive candidate. Compare generated
   DDS contracts, client/Agent compatibility, and parameter and output-order
   migration. Preserve the prior image, parameters and CM5 release.
5. Develop offline native mission, RTL and precision-landing acceptance
   cases. Use recorded or synthetic inputs for estimator loss, target expiry,
   stale evidence and ambiguous ACK/state. Maintain separate independent
   safety review and hardware authorization.

## B. Hardware student and bench operator

| Priority and dependency | Owner | Evidence and uncertainty | Corrective action and acceptance |
| --- | --- | --- | --- |
| P0, before powered follow-up | Hardware student | NxtPX4v2 identified. PCB subrevision and connector orientation remain open. | Photograph PCB markings and trace GNSS/ELRS and sensor harnesses with power removed. Record the revision and connector map. Share only sanitized board and firmware metadata. |
| P0, after revision and harness inventory | Hardware student and bench operator | FC powers up on battery. ESC power, startup and channel mapping are unknown. | Own ESC wiring and voltage checks, motor channel mapping and separately authorized propeller-free motor spin checks. Account for the silkscreen erratum. [ESC checklist](ESC_BENCH_CHECKLIST.md) |
| P1, after physical GNSS wiring and safe bench authorization | Hardware student and firmware lead | Driver sees zero bytes. Cause beyond the driver input is unresolved. | Own the physical GNSS integration and verify receiver supply and signal routing. Defer live GPS testing until wiring is complete. Record fresh native GPS samples, then typed DDS updates and a qualifying fix. Separately record valid estimator position/altitude, heading and home; unresolved prerequisites stay open. |
| P1, after offline recovery fixtures and operator approval | CM5 owner and operator | Prior restart passed and later units were inactive. Boot policy and physical recovery unverified. | Reconcile enablement and run reviewed cold-boot, UART reconnect, power-cut and sustained-monitoring cases independently. Accept bounded recovery, isolation, fresh transport and passive state throughout each applicable check. [Recovery checklist](COLD_BOOT_CHECKLIST.md) |

## C. Independent safety review

| Priority and dependency | Owner | Evidence and uncertainty | Corrective action and acceptance |
| --- | --- | --- | --- |
| P2, after board provenance and bench checks | Firmware lead and independent reviewer | Modern source offers a board candidate and the required DDS outputs. Exact PCB support, image provenance and rollback are unresolved. | Recommend evaluating a maintained board-supported firmware for future command-capable missions. Compare it with a narrowly scoped vendor DDS backport. Qualify bootloader/board metadata, sensor and timer mappings, resource fit, settings migration and matched generated interfaces on separate hardware. Preserve the legacy image/release and demonstrate rollback before any production proposal. Passive deployment and native code inspection need no immediate migration. |
| P2, after firmware and hardware qualification | Safety reviewer, operator and flight controls owner | No physical ROS command authority, confirmed actuation or autonomous flight evidence. | Review bounded authority and ACK/state correlation, telemetry loss, operator override, native failsafes and launch vetoes. Require independent test approval, staged bench validation and separate flight authorization before any physical mission or RTL trial. |
| P2, after isolated target validation and flight safety review | Vision lead and independent reviewer | Native precision landing exists. Physical target integration is unverified and native throw is absent from the pin. | Review precision landing separately, including target loss and safe fallback. Keep Throw Launch in isolated SITL. A distinct hardware safety case would need measured airframe readiness, release veto and recovery evidence. Firmware availability alone cannot approve either feature. |
