# H743 CM5 deployment infrastructure report

Date: 2026-12-16 (America/Chicago). Branch: `feature/h743-cm5-deployment`.
Base: `ab99c44` from fetched `origin/main`. Original checkout and other agent
worktrees were left unchanged. No merge or physical device access occurred.

## Implemented decisions

| Area | Change |
| --- | --- |
| H743 candidate | Explicit `DRONE_HARDWARE_PROFILE=h743_v2`, requiring existing `modern_px4` schemas and PX4 `935addf1d6bec6e955b155494a52e7eb4b750eb3`; no guessed board identity or UART mapping |
| Environment | Strict literal parser; reject expansions, duplicate/unknown keys, invalid transports, paths, baud/port/domain ranges and profile combinations; never source the operator file |
| Dependencies | Check Agent v2.4.2 source marker and binary digest, Humble Fast DDS 2.6.x/Fast CDR 1.x ABI, shared-library resolution and ARM64 executable headers |
| Offline builds | `DRONE_OFFLINE=1` checks preinstalled rosdep dependencies; records package versions and platform without apt/rosdep installation |
| Recovery | Keep fsynced journal/atomic symlink protocol; reject missing release components before selection; validate candidate pin before stopping services |
| Units | Preserve passive stack `Wants`/`After` Agent ordering and filesystem hardening; replace infinite retry with three starts/300 seconds, 15-second delays, on-failure restart |
| Device access | Check character-device type and runtime permissions without opening/probing serial devices; explain dialout/container GID failures |

`h743_v2` is deployment metadata paired with an existing compiled schema profile.
Legacy and modern contracts are preserved. No adapter, safety policy, authorization,
ACK, mission FSM, firmware parameter or actuator path was changed.

The original install/update/verification pipeline and reviewed audit regressions
were reused. The additional rollback fixtures came from
`origin/codex/cm5-software-only-audit` (`dfd837f`); the branch itself was not merged.
Read compatibility reports, project status, QA release gates and recent development
remediation reports before selecting checks. Existing ARM64/hardware release gates
remain unresolved.

## Upstream verification

Executed `git ls-remote` on official repositories:

```text
PX4 v1.18.0 annotated tag: e148285b4e272964ae94e7f8a35fdde23a04c638
PX4 v1.18.0 commit:        935addf1d6bec6e955b155494a52e7eb4b750eb3
Agent v2.4.2 commit:      57d086216d01ec43121845d385894a25987f8a2c
```

The [official v1.18 release](https://github.com/PX4/PX4-Autopilot/releases/tag/v1.18.0)
is stable. The [PX4 version matrix](https://docs.px4.io/v1.18/en/middleware/uxrce_dds#version-selection)
specifies Agent 2.4.2 for Humble / Fast DDS 2.6.x. The pinned
[client Kconfig](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/src/modules/uxrce_dds_client/Kconfig)
defaults DDS v3 off, and the pinned
[CORVON board target](https://github.com/PX4/PX4-Autopilot/blob/935addf1d6bec6e955b155494a52e7eb4b750eb3/boards/corvon/743v2/default.px4board)
enables the XRCE client. Custom firmware must preserve the reviewed v2 selection.
Changing topics or a profile label cannot convert a message ABI.

## Executed validation

Environment: local WSL Ubuntu 22.04, **x86_64**, Python 3.10, ROS Humble available.
No local LXD/Docker/ARM64 cross-toolchain or QEMU command was available. No remote
CM5 environment was accessed. Firmware archives were read from existing local Git
objects with `GIT_NO_LAZY_FETCH=1`; another agent's firmware checkout was not modified.

From this worktree in WSL:

```bash
PX4_H743_SOURCE=/mnt/c/Users/hoang/.codex/worktrees/h743-px4-compatibility/drone_project/.h743-validation/PX4-Autopilot \
PX4_LEGACY_SOURCE=/mnt/c/dev/drone_project/.phase6/compat-validation/vendor-firmware \
PX4_MODERN_SOURCE=/home/hoang/PX4-Autopilot \
PX4_MODERN_COMMIT=97a3c7f01793e2b0b9e5a30425b8e88e69741f27 \
GIT_NO_LAZY_FETCH=1 python3 -m unittest discover -s deployment/cm5/tests -v
CM5_TEST_SYSTEMD=1 python3 -m unittest discover -s deployment/cm5/tests -p test_systemd.py -v
```

- Final deployment suite: **50 discovered, 48 passed, 2 opt-in skips**; no failures.
  [Captured output](docs/qa/h743_cm5/deployment-tests.txt).
- Separate actual systemd user-manager test: **1 passed**, 61.503 seconds. Only a
  uniquely named temporary `/bin/false` service was started. Three allowed starts
  exhausted the retry budget; terminal failure persisted beyond the restart delay.
- Pinned H743 schema archive/staging/file verification: **260 messages / 261 total
  message+service schema files**; no generated definitions were patched. Legacy
  and historical modern exact-schema tests also executed.
- Covered malformed configuration, absent dependencies, wrong DDS ABI, wrong
  architecture, Agent provenance/digest failures, unresolved libraries, missing or
  inaccessible devices, incomplete releases, corrupt journals, disk errors,
  interrupted activation and both initial/subsequent rollback.
- Static checks: `bash -n` for every CM5/test shell entry point,
  `python3 -m compileall -q deployment/cm5`, `git diff --check` and modified
  Markdown link resolution passed. `systemd-analyze verify` on both unit files
  exited 0; it also reported unrelated host-unit and Windows-mount permission
  warnings. Installation explicitly uses mode 0644 for unit files.

An initial full run failed only the new systemd assertion: Jammy logged the
start-limit refusal but retained `Result=exit-code`, rather than `start-limit-hit`.
The revised test checks the actual terminal failed state and stable restart count
for longer than RestartSec. It retains the three-start bound. This was a test
interpretation correction, not a relaxation of the service policy.

The two final-suite skips are the opt-in ROS launch and actual systemd tests.
The latter was executed separately as above. ROS launch with health observation
is validated on the separate health branch; it is not counted as this branch's
ARM64 or firmware/runtime acceptance.

## Changed files and handoff

- `deployment/cm5/runtime_config.py`, `lib.sh`, `run.sh`: configuration, release,
  serial access and runtime dependencies.
- `build.sh`, `verify.sh`, `install.sh`, `update.sh`, `activation.py`: offline
  preparation, dependency provenance, early refusal and completeness checks.
- `systemd/drone-{agent,stack}.service`, `config/drone.env.example`: bounded
  startup and explicit hardware selection.
- `tests/test_{deployment,activation,runtime_config,systemd}.py`: regressions.
- `.gitattributes`, `README.md`, `OFFLINE_DEPLOYMENT.md`, this report and QA output:
  portable scripts, reproducibility and evidence.

Use [the offline procedure](deployment/cm5/OFFLINE_DEPLOYMENT.md). Push only the
assigned feature branch; the final chat handoff identifies its commit SHA.
Recommended integration: review firmware identity/schema compatibility first,
then this deployment branch, then `feature/hardware-health-diagnostics`.
Reconcile the installer dependency/config lines and retain the diagnostic-msgs
dependency when combining the independently based branches. No branch was merged.

## Remaining limits

Production ARM64 release build, real LXD permissions, systemd system-manager cold
boot, USB/UART mapping, reconnects, physical power cuts, actual firmware identity,
live XRCE interoperability and flight acceptance are **not executed/qualified**.
No emulated ARM64 result is presented. Apt packages are ABI-checked and recorded,
not locked by this repository: preserve an exact provisioned image/package snapshot
for reproducible offline builds. Cross-profile rollback must restore matching
operator configuration; the release journal does not roll back `/etc`, the Agent
or root-managed infrastructure. Missing hardware deliberately prevents full
activation acceptance, while bounded retries and passive monitoring fail safely.
