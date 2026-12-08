# Phase 7B acceptance

**Historical bench integration recorded. Current runtime acceptance blocked. Cold boot pending operator approval.** The activation journal records selection of `bacee141c4859fc510e360e357de509b64a833cf` at 03:14:08 UTC on December 8. The journal marks the selection verified and has no previous release. Activation success indicates its transport gate passed at that time. The supplied milestone history records a supervised Agent/stack restart and passive verification. Raw post-restart samples and restart counts were unavailable to this audit.

| Check | Current result |
| --- | --- |
| Release provenance and installed applications | PASS. Current symlink, activation journal and build verifier agree. ARM64 Ubuntu 22.04, Humble, installed executables/interfaces and 184 firmware-matched schemas verified. |
| Profile, domain and transport settings | PASS configuration. `legacy_1_14_passive`, domain 0, legacy UDPv4 profile and `ROS_LOCALHOST_ONLY=0`. Source config puts ROS and the serial Agent in the isolated loopback namespace. The expected Agent is v2.4.2 on TELEM1 at 921600 baud with built-in UDPv4. No live participant was inspected. |
| Systemd startup and dependencies | PASS configuration. Recovery helper dispatches Agent and stack from the selected release. Both bind to, follow and join the namespace anchor. Stack wants and follows Agent. Stack temporary runtime directory mode is 0700. |
| Runtime device access | PASS metadata. Outside the restricted shell, `/dev/px4` is a mode-0660 character device owned by root:dialout, and the runtime account is in dialout. Actual open and ownership by a running Agent remain unverified. |
| Fresh PX4 and ROS application topics | BLOCKED currently. Agent, stack and anchor are inactive with PID 0. Historical typed telemetry and the activation gate cover the earlier session. Required app streams are `/drone/state`, `/drone/safety_status` and `/drone/mission_state`. |
| Passive restrictions | Configured. Historical gate required read-only and monitor-only parameters, disarmed fresh status, standby mission, blocked permissions and zero FMU input publishers. Current live proof is blocked. |
| Health and unexpected restarts | Units inactive. Agent and stack disabled, anchor static. Each shows `NRestarts=0` in the sampled service manager. Zero with inactive units establishes no period of runtime stability. Privileged journal access was unavailable. |
| Activation and rollback | Prior candidate `48e0d1e895e2b7f818ddd437277fa7b8c02c15a2` rolled back after the launch temp-file error. Current journal has `previous=null`, so there is no recorded runtime-verified rollback release for that transaction. No activation or rollback attempted during this audit. |
| Full hardware and cold boot | Open. GPS freshness is an independent full hardware gate. Current disabled units require an operator decision about intended boot enablement. |

[Phase 7B deployment reference](../../../deployment/cm5/PHASE7B.md) · [Sanitized evidence](evidence/2026-12-08.md)
