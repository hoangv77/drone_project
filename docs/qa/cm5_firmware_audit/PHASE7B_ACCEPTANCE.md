# Phase 7B acceptance

**Recorded operator session passed activation and controlled-restart transport verification.** Release `bacee141c4859fc510e360e357de509b64a833cf` was installed at `/opt/drone/releases/bacee141c4859fc510e360e357de509b64a833cf.l6FQyifm`. Results below apply to that session on the physical CM5. [Operator evidence](evidence/2026-12-08.md)

| Check | Recorded operator result |
| --- | --- |
| Build and activation | All 184 pinned PX4 schemas verified. Activation exited 0 and the journal recorded `phase=verified`. |
| Systemd and restart | Agent and stack started successfully, remained active with `NRestarts=0` during verification, and completed a controlled restart. Post-restart transport verification exited 0. |
| Typed PX4 telemetry | Fresh, advancing `vehicle_status`, `vehicle_attitude`, `vehicle_local_position` and `sensor_combined`. |
| Application outputs | `/drone/state`, `/drone/safety_status` and `/drone/mission_state` streamed. |
| Passive restrictions | `px4_interface_node.read_only=true`, `state_machine_manager.monitor_only=true`, zero observed `/fmu/in/` publishers, PX4 disarmed and mission in STANDBY. |
| DDS isolation | Agent, stack and namespace anchor joined `net:[4026532585]`. It contained only loopback and a multicast route via loopback. Processes inside discovered the drone topics. The normal LXD graph in `net:[4026532688]` could not discover them. Namespace IDs are session-specific. |
| Temporary files | `RuntimeDirectory=drone-stack-tmp`, `RuntimeDirectoryMode=0700` and `Environment=TMPDIR=/run/drone-stack-tmp`. Live launch used `/run/drone-stack-tmp/launch_params_*`. |
| Activation history | Candidate `48e0d1e895e2b7f818ddd437277fa7b8c02c15a2` rolled back after a temp-file error. The successful transaction records `previous=null`, so it supplies no runtime-verified rollback predecessor. |

**Later read-only snapshot.** The selected release remained verified on disk and passed build/config checks. Agent and stack were inactive and disabled. The namespace anchor was inactive and static. All three showed PID 0. Zero restarts in that snapshot gives no current runtime evidence. Device metadata showed `/dev/px4` as root:dialout mode 0660 and the runtime account in dialout. Live serial ownership and the reason for inactivity were unavailable in that snapshot.

**Open gates.** Automatic cold boot, physical UART disconnect/reconnect, power-cut recovery, on-target recovery with a verified predecessor and sustained monitoring remain unproven. Full hardware freshness remains open, including GPS, odometry and failsafe flags. Historical transport success covers four PX4 streams and passive application behavior. [Cold-boot and recovery checklist](COLD_BOOT_CHECKLIST.md) · [Phase 7B runbook](https://github.com/hoangv77/drone_project/blob/ccd607918f46d3fc60a3da4db508c9d14300fc2f/deployment/cm5/PHASE7B.md)
