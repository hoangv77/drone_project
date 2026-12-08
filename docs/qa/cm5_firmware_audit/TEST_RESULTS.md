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
