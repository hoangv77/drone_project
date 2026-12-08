# Release gates

| Scope | Status and required evidence |
|---|---|
| Phase 9 isolated tracker development | CONDITIONAL. Use isolated image and TF fixtures, explicit family/ID and measured calibration. Consume the validated stream and independently require measurement-time tag poses. |
| CM5 passive transport | PASS in the recorded operator session for release `bacee141c4859fc510e360e357de509b64a833cf`. Managed activation and controlled restart passed. Four fresh typed PX4 streams, three app streams, namespace isolation, read-only/monitor-only behavior, disarmed/STANDBY and zero FMU input publishers were observed. A later snapshot found the units inactive. [Phase 7B acceptance](../cm5_firmware_audit/PHASE7B_ACCEPTANCE.md) |
| CM5 deployment reliability and full hardware freshness | OPEN. Cold boot, physical UART reconnect, power-cut recovery, on-target recovery with a verified predecessor and sustained monitoring remain pending. Verify startup policy, clocks, journal recovery and fresh supported hardware sources. GPS had no native samples and a dedicated receiver is unconfirmed. Legacy battery and landed state remain unknown. [Recovery checklist](../cm5_firmware_audit/COLD_BOOT_CHECKLIST.md) |
| Physical flight | NOT READY. Resolve actual board/build provenance, GNSS/estimator readiness, ESC power and output mapping, and command authority and ACK/state correlation. Require independent validation of firmware migration, failsafes and any command-capable deployment or precision landing. |
| Physical Throw Launch | NOT READY. Prohibited. Requires a separate independently reviewed envelope, release veto and recovery safety case with staged hardware evidence. |

Fast GitHub checks run syntax and deterministic regressions. The extended job is restricted to a manual trusted main run on a preprovisioned software-only SITL host. Run it on reviewed release candidates in equivalent isolation before promotion. Preserve failed SITL reports and ROS XML. A negative-case detection success does not override a failed safe-terminal verdict. Hardware validation remains a separate approval gate.
