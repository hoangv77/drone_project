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

## NxtPX4v2 audit and resumed verification

The SSH interruption removed the scratch checkout and partial build from
`/tmp`. The original checkout and its untracked operator notes survived.
The resumed feature branch and validation output use ignored persistent
workspace directories. No physical services, serial devices or flight
hardware were used.

| Check | Result |
| --- | --- |
| Vendor history, board definitions, sensor/timer tables, DDS and Navigator | Six automated source checks passed, covering the reported vendor pin, its immediate Nxt-Dual child and the checked upstream releases. |
| v1.18.0 package and candidate interfaces | Release image metadata and digest passed. Compared six named message contracts against the legacy source and the modern SITL pin. [Candidate evidence](NXTPX4V2_BUILD_VERIFICATION.md#v1180-release-and-interface-evidence) |
| Integration-base CM5 fixtures, before SSH interruption | 37 passed, zero failed, two skipped. Schema verification passed for 184 legacy and 272 modern definitions. The disconnected ROS launch and user-manager fixture were skipped by discovery. Counts recovered from the earlier console output. |
| Disconnected Humble legacy overlay | Four packages built and 184 installed schemas verified. Colcon reported 103 passed, zero errors, failures or skips. The standalone disconnected passive launch/interlock test also passed. |
| Disconnected Humble modern overlay | Four packages built and 272 installed message/service schemas verified. Colcon reported 155 passed, zero errors, failures or skips. The standalone disconnected passive launch/interlock test also passed. This overlay used the modern SITL pin. |
| Exact Phase 7B deployment commit fixtures, resumed | 41 passed, one failed, three skipped. The legacy rollback fixture stopped at its namespace check. A child process in the sandbox could not read the mocked service PID's namespace under `/proc`. A focused rerun with the single namespace lookup stubbed passed and reached rollback. This rerun exercises rollback logic with mocked systemd and temporary paths. |
| Deterministic simulation and Phase 2D evidence | Simulation discovery passed 37, skipped one. Retried just the skipped model-allocation fixture with the two pinned Gazebo model files and it passed. All six Phase 2D diagnostics and retained evidence checks passed. |
| Vision discovery | 15 passed, zero failed, six skipped because the installed Humble vision overlay was unavailable. |
| Static checks | 13 CM5 shell files, nine Python files and changed Markdown targets and whitespace passed. |

The sandbox could not connect to the systemd user bus. The opt-in root
systemd fixture and physical acceptance were outside the session scope. No clock-qualified SITL campaign ran. Gazebo and a qualified
SITL runtime were unavailable. No controller firmware rebuild ran because the
installed build inputs and ARM cross-toolchain were unavailable. The isolated
Humble companion checks ran on ARM64 Ubuntu 22.04 and used the repository's
legacy and modern SITL pins.
