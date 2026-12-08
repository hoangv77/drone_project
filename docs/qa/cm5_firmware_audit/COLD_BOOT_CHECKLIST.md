# Controlled cold-boot acceptance

**Pending for cold boot.** The previous operator session passed a controlled restart. The later audit snapshot observed inactive units. This checklist requires separate operator authorization for physical work.

1. Obtain operator approval for the exact power-cycle scope and window. Confirm aircraft disarmed and propellers removed. Record UTC, boot identity, selected release, firmware identity, activation phase and current unit states. Confirm intended LXD autostart and systemd enablement separately. Agent and stack were disabled in the later snapshot. Record intended policy and obtain operator agreement before any enablement change.
2. Agree on a safe stop and recovery procedure with the operator. The current journal has no recorded verified predecessor. Keep the reviewed release, passive profile and controller configuration fixed.
3. After the approved boot, record the new boot identity and verify automatic container and unit startup. Check UTC, startup order, namespace membership, loopback-only interfaces, private stack temp directory mode, service health and restart counts.
4. Confirm the expected release and journal phase. Check read-only controller version/domain/XRCE readouts, serial metadata and exclusive Agent ownership through process metadata. Collect filtered boot journal evidence for serial, XRCE and temporary-file startup issues.
5. In the existing isolated namespace, run the selected release's transport verifier as documented. Record advancing timestamps on four typed PX4 streams with one writer each, all three streaming application outputs, fresh disarmed status, standby mission, read-only/monitor-only settings, blocked permissions and zero FMU input publishers. Confirm ordinary domain-0 participants outside the namespace cannot see the graph.
6. Run the separate read-only hardware verifier and record failed or skipped checks, including GPS and the lack of legacy landed-state evidence. Sample health and restart counters again. Save UTC, commands, exit status and sanitized evidence.

Pass the passive cold-boot gate only with automatic startup, fresh transport and passive behavior, and no unexpected restarts during observation. Record full hardware freshness separately. Stop acceptance on a failed prerequisite and have the operator apply the agreed recovery procedure. [Phase 7B runbook](https://github.com/hoangv77/drone_project/blob/ccd607918f46d3fc60a3da4db508c9d14300fc2f/deployment/cm5/PHASE7B.md)

## Independent recovery cases

- Physical UART reconnect. Record detection of transport loss and stale data, bounded recovery after reconnect, single serial Agent ownership and newly advancing typed samples. Confirm the passive posture after recovery.
- Power-cut recovery. Start in an approved bench environment with an agreed recovery plan and a preserved baseline. Qualify interrupted journal states in offline fixtures first. On target, record boot identities, journal and selected release consistency, namespace isolation and fresh passive transport. A missing verified predecessor requires the documented operator recovery path.
- Sustained monitoring. Agree on the observation duration and permitted transport/data gaps before the run. Retain timestamps, publisher counts, service counters, clocks and journal evidence across the full window, including application continuity and absence of FMU input publishers.

Each of these cases is pending. Record full hardware freshness separately from passive transport and retain the failure or skip for any missing source or unexercised scenario.
