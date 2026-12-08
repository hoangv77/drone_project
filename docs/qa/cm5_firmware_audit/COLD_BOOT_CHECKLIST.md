# Controlled cold-boot acceptance

**Pending.** No reboot, power cycle, service start or restart was performed.

1. Obtain operator approval for the exact power-cycle scope and window. Confirm aircraft disarmed and propellers removed. Record UTC, boot identity, selected release, firmware identity, activation phase and current unit states. Confirm intended LXD autostart and systemd enablement separately. Agent and stack were disabled at audit time.
2. Agree on a safe stop and recovery procedure with the operator. The current journal has no recorded verified predecessor. Keep the reviewed release, passive profile and controller configuration fixed.
3. After the approved boot, record the new boot identity and verify automatic container and unit startup. Check UTC, startup order, namespace membership, loopback-only interfaces, private stack temp directory mode, service health and restart counts.
4. Confirm the expected release and journal phase. Check read-only controller version/domain/XRCE readouts, serial metadata and exclusive Agent ownership through process metadata. Collect filtered boot journal evidence for serial, XRCE and temporary-file startup issues.
5. In the existing isolated namespace, run the selected release's transport verifier as documented. Record advancing timestamps on four typed PX4 streams with one writer each, all three streaming application outputs, fresh disarmed status, standby mission, read-only/monitor-only settings, blocked permissions and zero FMU input publishers. Confirm ordinary domain-0 participants outside the namespace cannot see the graph.
6. Run the separate read-only hardware verifier and record failed or skipped checks, including GPS and the lack of legacy landed-state evidence. Sample health and restart counters again. Save UTC, commands, exit status and sanitized evidence.

Pass the passive cold-boot gate only with automatic startup, fresh transport and passive behavior, and no unexpected restarts during observation. Record full hardware freshness separately. Stop acceptance on a failed prerequisite and have the operator apply the agreed recovery procedure. [Phase 7B runbook](../../../deployment/cm5/PHASE7B.md)
