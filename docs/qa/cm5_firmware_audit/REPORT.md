# CM5 firmware compatibility audit

Audit date: 2026-12-08 UTC. Deadline: 2026-12-18. Scope: firmware source review and read-only deployment inspection on the ARM64 Jammy LXD environment on Raspberry Pi Compute Module 5 Rev 1.0.

**Decision.** Retain `legacy_1_14_passive` for bench telemetry. The installed firmware and current ROS deployment cannot fulfill the complete physical mission requirements. The vendor source lacks native Throw Launch, and the current deployment has no command authority. Waypoint missions, return and precision landing have native source implementations, with physical prerequisites and behavior still unverified. Phase 7B has historical bench evidence and a verified release selection. Current runtime and cold-boot acceptance remain open.

The December 8 controller-console evidence identifies custom PX4 v1.14.3 at `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c`, DDS domain 0 and a connected serial XRCE client. The pinned commit adds the MicoAir H743-AIO target (`boards/micoair/h743-aio`). The retained console summary has no exact hardware architecture or board revision field. Treat H743-AIO as the source target consistent with this pin and obtain a sanitized `ver all` excerpt to confirm the actual board and build identity. The Raspberry Pi identity is for the companion computer. [Pinned historical controller evidence](https://github.com/hoangv77/drone_project/blob/1be69a1a1515ab9e7e33ceacfb64c9235f8c808a/docs/qa/cm5-xrce-debug.md#december-8-follow-up) · [Vendor source revision](https://github.com/Minderring/PX4-Autopilot/commit/4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c)

- [Firmware capabilities and modern SITL comparison](FIRMWARE_CAPABILITY_MATRIX.md)
- [Compatibility gaps](COMPATIBILITY_GAPS.md)
- [Phase 7B acceptance](PHASE7B_ACCEPTANCE.md)
- [Controlled cold-boot checklist](COLD_BOOT_CHECKLIST.md)
- [Test results](TEST_RESULTS.md) and [sanitized diagnostics](evidence/2026-12-08.md)
- [Development assignments](NEXT_STEPS.md)
