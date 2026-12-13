# P0 checkpoint

December 13, 2026. Branch `codex/p0-clock-ack-recovery-remediation` starts at
`2fed67a7344b6d7d7f09be00b11b0791ddb1a342`. Working tree was clean. All requested
remote branches fetched; remediation tip is unchanged since December 11.

- Reuse cumulative stack remediation; clock/ACK, safety qualification and
  preflight branches are ancestors. Do not merge overlapping branches.
- Baseline focused Python checks: ACK/pointwise clock 5, clock 3, supervisor 6
  passed; logs in `p0/evidence/`.
- Hypotheses: offline ACK proof misses wall/steady discontinuity; mission ground
  termination can accept missing/contradictory safety or cached vanished writers.
  Reproduce deterministically before correction. Preserve uncertain ARM latches.
- WSL Ubuntu 22.04 has Humble, compilers, a loopback-only namespace and cached
  modern/legacy builds in `/home/hoang/drone-px4-compat-20261117/`.
  PX4 checkout matches pin; installed Agent checkout describes v2.4.3, not
  required v2.4.2. No native Ubuntu runner identified; no live qualification.
- Next: focused failing regressions; minimal fail-closed corrections; matching
  ROS builds/tests, historical replay, compatibility checks; final report/push.
- Physical authority and release envelope remain unchanged; P0 not complete.
