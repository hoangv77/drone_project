# P0 checkpoint

December 13, 2026. Branch `codex/p0-clock-ack-recovery-remediation`.
Baseline `2fed67a7344b6d7d7f09be00b11b0791ddb1a342`; final code/CI candidate
`f08f965ac01e27529bec102a5a168580e927ec3a`. Published remediation baseline is
unchanged since December 11. Requested remote branches reviewed; no merges.

- Implemented raw integer clock replay gates, offline ACK discontinuity and
  interval checks with separate dispatch wall time, and agreeing live ground
  evidence/source invalidation in both mission wrappers. No permissive ACK fix.
- Fresh results: 67 deterministic simulation checks; 13 historical replay checks;
  153 modern and 102 legacy ROS XML leaf cases passed. Core: 42 passed, 5 new.
  Both exact schema profiles verified (272 modern/184 legacy); cached builds reused.
- Offline deployment: 40 passed/2 skipped (passive overlay and real systemd case).
  Separate modern passive launch passed. Separate legacy passive launch FAILED:
  safety-monitor child SIGSEGV during intentional conflicting-writer shutdown.
- One GDB diagnostic did not reproduce SIGSEGV; inferior exited normally. Its
  fixture failed the expected process-name assertion because the label became
  `gdb`. No crash stack/root cause. Keep the original failed result; do not loop.
- Wrapped WSL idle/workload timing passed; workload 295.750 s, maximum step
  0.0897 ms, cumulative change 0.0970 ms, gap 54.122 ms. Overall integrated run
  FAILED on legacy passive shutdown. Wrapper restored prior time settings.
  Earlier unwrapped WSL timing/adapter failure and harness errors are retained.
- Hosted fast CI passed: run 49175371920 on f08f965. Extended manual main job
  skipped. Documentation/evidence delivery follows in later commits.
- Evidence/report: `P0_REMEDIATION_REPORT.md`, `p0/evidence/` (logs, XML, hashes,
  harness snapshots). Historical replay exports exact Git bytes; Windows CRLF
  checkout digest failure is retained, originals untouched.
- Local WSL caches: `/home/hoang/drone-px4-compat-20261117/{modern_px4,legacy_1_14_passive}`;
  Agent v2.4.2: `/var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent` (default
  checkout is v2.4.3); pinned replay venv: `/var/tmp/drone-phase2a-w1w4qy6u/lab-venv`.
- Next engineering: capture symbolized passive shutdown failure; qualify a native
  Ubuntu runner and native-to-Agent event-time bound; establish operational ACK
  identity; only then qualify admitted launch/timeout/abort recovery transitions.
  Historical Gazebo SIGABRT and physical/ARM64 acceptance remain separate blockers.
- P0 INCOMPLETE. No physical endpoints, deployment changes, authority expansion,
  release-envelope/dynamics changes, PX4 rebuild, powered campaign or main merge.
