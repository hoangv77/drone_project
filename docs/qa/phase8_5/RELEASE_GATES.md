# Release gates

| Scope | Status and required evidence |
|---|---|
| Phase 9 isolated tracker development | CONDITIONAL. Use isolated image and TF fixtures, explicit family/ID and measured calibration. Consume the validated stream and independently require measurement-time tag poses. |
| CM5 passive deployment | Phase 7B on ARM64 demonstrated passive typed telemetry, isolation and controlled restart at `bacee141`. Cold boot, UART reconnect, power-cut recovery, rollback predecessor and sustained freshness remain open. Preserve the verified physical profile. [Phase 7B acceptance](../cm5_firmware_audit/PHASE7B_ACCEPTANCE.md) |
| Candidate NxtPX4v2 firmware | Offline evaluation only. Reconcile installed build provenance and retain original rollback artifacts. A candidate needs exact board/PCB, bootloader and output-order review, version-matched ROS interfaces, and independent safety qualification. [Board verification](../cm5_firmware_audit/NXTPX4V2_BUILD_VERIFICATION.md) |
| Physical flight | NOT READY. Resolve command authority and ACK correlation limitations, verify source identity and hardware telemetry, and obtain independent validation of operator and PX4 failsafes. |
| Physical Throw Launch | NOT READY. Prohibited. Requires a separate independently reviewed envelope, release veto and recovery safety case with staged hardware evidence. |

Fast GitHub checks run syntax and deterministic regressions. The extended job is restricted to a manual trusted main run on a preprovisioned software-only SITL host. Run it on reviewed release candidates in equivalent isolation before promotion. Preserve failed SITL reports and ROS XML. A negative-case detection success does not override a failed safe-terminal verdict. Hardware validation remains a separate approval gate.
