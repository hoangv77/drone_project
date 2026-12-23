# Stable Nxt-Dual software evidence

See the [migration report](../../PX4_STABLE_FIRMWARE_MIGRATION.md) for release
selection, results and open gates. [Upstream provenance](upstream.json) records
official immutable source/release evidence. [Evidence hashes](evidence-sha256.json)
cover copied original log/XML bytes; Git attributes disable newline conversion.

The stable build compiled exact release schemas and all three consumers from
the isolated feature worktree. Its scoped ROS targets were
`test_h743_telemetry` (shared by both stable profiles), `test_safety_policy`,
`test_mission_machine` and `test_mission_node`, followed by a disconnected
`test_passive_ros.py` run. No firmware process or physical transport was used.

Reproduce using prepared Humble dependencies, exact official firmware/message
Git objects and a **new persistent** output directory:

```bash
bash deployment/cm5/tests/validate_h743.sh "$NEW_PERSISTENT_OUTPUT" \
  "$PX4_SOURCE" "$PX4_MSGS_SOURCE" nxt_dual_px4_1_18_passive
```

For source-backed deterministic tests, set `PX4_NXT_SOURCE`, `PX4_H743_SOURCE`,
`PX4_H743_MSGS_SOURCE`, `PX4_LEGACY_SOURCE`, `PX4_MODERN_SOURCE` and
`PX4_MODERN_COMMIT` to the pins documented in the migration report, then run:

```bash
python3 -m unittest discover -s deployment/cm5/tests -v
python3 -m unittest discover -s drone_project/simulation/test -v
PYTHONPATH=drone_project/vision python3 -m unittest discover -s drone_project/vision/test -v
```

Early path-expansion, shell-option and missing-temporary-overlay failures are
retained alongside successful executions. They are orchestration failures,
not firmware/schema passes. The original temporary stable build/XML tree
disappeared after completion for an unknown reason; its captured completion
log is retained. No deletion was performed by this task. Legacy consumer tests
use persistent storage after independently checking the complete cached legacy
message set; cached application binaries are not used for those tests.

Live stable SITL, command ACK/event-time qualification, ARM64/systemd and
physical UART/sensor/motor/flight checks remain separate pending gates.
