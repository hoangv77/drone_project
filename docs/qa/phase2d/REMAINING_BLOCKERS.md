# Remaining safety and compatibility blockers

1. **Clock mapping and command identity.** Bound the native/Gazebo-to-Agent
   map and establish independent identity evidence before reviewing any
   correlation change. Retain replay defenses and uncertain-command handling.
2. **Startup completeness.** Capture the first readiness gate to fail, source
   leases and continuous dwell resets, plus command terminal status on a
   qualified host. The previous calibration fix does not close the later
   readiness and ACK failures.
3. **Recovery evidence.** Qualify fixture observability, contact and propulsion
   measurements and a recoverable envelope. Retain the powered adverse failure.
   Any proposed fixture or control behavior change needs independent review.
4. **Physical compatibility.** The CM5 profile is telemetry-only. Firmware
   capability and connector/estimator provenance, usable position/home/heading,
   GPS availability, and verified landed/disarmed evidence remain outstanding.
5. **Vision-to-mission handoff.** Calibration, exact-time transforms, target
   tracking, PX4 interface compatibility and an independently reviewed landing
   envelope remain gating work. Visual landing permission stays false.

[Acceptance scope](REPORT.md) ·
[Roadmap toward December 18, 2026](../vision_navigation_audit/REMAINING_SOFTWARE_TASKS.md)
