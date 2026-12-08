# Test results

| UTC on 2026-12-08 | Check | Outcome |
| --- | --- | --- |
| 05:08–05:09 | Fetch and inspect project | Phase 7B base matched the fetched branch at bacee141c4859fc510e360e357de509b64a833cf. Created audit branch in that checkout. Preserved the separate main checkout and its untracked desktop diagnostic. |
| 05:08–05:10 | Inspect exact vendor source and modern DDS map | Reviewed board, Navigator, landing-target path, throw search and DDS interfaces. Modern exports battery, landed-state and command ACK. |
| 05:08–05:09 | Reuse installed release with build verifier | Exit 0. Platform, overlay, executables/interfaces and 184 schemas passed. |
| 05:08–05:10 | Runtime config and unit/device metadata | Restricted shell hid the serial device. Configuration passed outside the sandbox. Serial mode and runtime group confirmed. Managed units inactive in both views. |
| 05:09 | Current journal | Restricted journal showed no entries. Noninteractive elevated journal read required a password. |
| Final review | Staged diff and relative links | Checked whitespace with Git and validated the relative Markdown targets with Python. |

Current live ROS and telemetry checks were blocked by inactive units. Cold boot, reconnect, activation, rollback and motor/flight checks were outside this read-only execution. Reused the existing DDS investigation and the installed build. [Sanitized diagnostics](evidence/2026-12-08.md)

## Follow-up source and offline verification

| Check | Result |
| --- | --- |
| Exact Git objects | Reviewed vendor source `4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c` and modern source `97a3c7f01793e2b0b9e5a30425b8e88e69741f27`. Compared target naming, serial/timer configuration, GPS startup and publication, DDS generation, Commander requirements and navigation sources. |
| CM5 Python discovery with both firmware pins | 45 tests. Initial run had 41 passes, three skips and one failure in the legacy rollback fixture. The sandbox could not confirm the stub process network namespace. Focused rerun outside the sandbox passed with stubbed systemd and temporary paths. Skips were sourced ROS overlay, opt-in root systemd namespace and systemd user manager. Both schema preparations verified, 184 legacy and 272 modern manifests. |
| Simulation Python discovery | 37 tests, 36 passed and one motor-allocation fixture skipped due to unavailable installed PX4 source in the fixture path. |
| Vision Python discovery | 11 tests, seven passed and four skipped because the installed Humble vision overlay was not active. |
| Documentation and shell checks | Checked relative Markdown links, patch whitespace and deployment/simulation shell script syntax. |
| Prior operator physical evidence | Activation exited 0 and journal reached verified. Managed services ran with zero restarts during verification; the controlled restart and post-restart verifier succeeded. Typed and app streams, passive interlocks, runtime temporary files and DDS isolation are recorded in the acceptance page. |
| Physical checks not run in this follow-up | Current live state, cold boot, UART reconnect, power-cut recovery, on-target rollback, long-duration monitoring, full hardware freshness, power and motor validation, and flight. No full ROS build, SITL flight campaign or live systemd namespace test was run. |

[Phase 7B acceptance](PHASE7B_ACCEPTANCE.md) · [Sanitized session evidence](evidence/2026-12-08.md)
