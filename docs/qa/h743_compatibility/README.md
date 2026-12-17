# H743 compatibility evidence

This directory retains offline compatibility test results for the versioned
H743 profile. See the [report](../../../H743_PX4_COMPATIBILITY_REPORT.md) for
pins, commands, interpretation and explicit hardware/ARM64 limitations.

- `h743-unit.txt`: real-source H743 schema checks and mocked transport refusals.
- `cm5-unit.txt`: existing deployment regressions plus H743 cases; skips are
  explicit. A passing mock host check is not a production Agent measurement.
- `upstream.json`: selected official release metadata and firmware asset identity.
- `results.json`: source hashes, tool/package identities and executed test counts.
- `test-results/`: XML from fresh H743 and rollback adapter executions.
- `validate_h743.sh` and `rollback.sh`: exact validation command drivers used.

Raw build/ROS logs remain in the reported WSL output directories. No physical
controller was used. The official firmware file was parsed only as offline data.
