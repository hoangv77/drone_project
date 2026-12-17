# Reproducible offline CM5 release preparation

This procedure prepares a release in a **disconnected development container**.
It does not start deployment units, contact a flight controller, flash firmware,
or qualify an ARM64 artifact for flight. Use the existing container name
`drone-ros2`; no recreation, reconfiguration or remote access was performed here.

## Inputs to stage before disconnecting

Record the ARM64 Jammy container image fingerprint, host kernel, installed
package versions, ROS apt snapshot and rosdep cache date. The container must
already have ROS 2 Humble, colcon, the dependencies from `install.sh`, PyYAML,
binutils and the generated-message build dependencies. Keep a package mirror or
an exported provisioned image with exact versions for repeat builds. Running
`install.sh` is an online provisioning step; it is not an offline installer.

Stage a clean application checkout at an approved full SHA and a complete local
Git repository containing the firmware object and its message/DDS blobs. Do not
use a shallow/promisor clone whose missing objects require network access.
Record SHA-256 hashes of transferred bundles and images; check them after transfer.

Stage `/opt/drone/agent-v2.4.2` from the reviewed Agent build:

- source tag `v2.4.2`, commit `57d086216d01ec43121845d385894a25987f8a2c`;
- Humble Fast DDS 2.6.x / Fast CDR 1.x libraries;
- `source.commit` containing that full SHA;
- `binary.sha256` produced in the prefix with `sha256sum bin/MicroXRCEAgent`.

The updated installer produces those provenance files when it builds the Agent.
An older prefix without them is rejected. Rebuild the pinned Agent in a clean
provisioning environment and archive the previous prefix for review. Do not add
provenance metadata to an unidentified existing executable. These local records
establish installation consistency, not a source-to-binary attestation.

Provision `/opt/drone/releases`, `/opt/drone/state`, the `drone-runtime` account,
the recovery helper and unit files using the reviewed installer in the isolated
development image. Units may be installed/reloaded; leave them stopped/disabled.
Retain the previous recovery helper, unit files, environment and release archive
with checksums. The installer refuses silently replacing different unit files.
It does not enable or start services.

## Build without fetching or installing dependencies

Run inside the already provisioned ARM64 Ubuntu 22.04 development userspace:

```bash
git status --short --branch
git rev-parse HEAD
uname -m
dpkg --print-architecture
cat /etc/os-release
export GIT_NO_LAZY_FETCH=1
PX4_SOURCE=/srv/offline/PX4-Autopilot
PX4_COMMIT=935addf1d6bec6e955b155494a52e7eb4b750eb3
git -C "$PX4_SOURCE" cat-file -e "$PX4_COMMIT^{commit}"
DRONE_OFFLINE=1 DRONE_HARDWARE_PROFILE=h743_v2 \
  bash deployment/cm5/build.sh "$PX4_SOURCE" "$PX4_COMMIT" modern_px4
```

`DRONE_OFFLINE=1` uses `rosdep check` and never runs `rosdep install`. Missing
dependencies stop the build. No platform bypass or architecture emulation is
provided. Keep network disabled externally when proving a completely offline
build, including local Git object availability. Colcon builds from local sources.

`h743_v2` is a deployment hardware selection paired with the existing
`modern_px4` schema ABI and the exact upstream v1.18.0 commit. It is not a new
command-enabled profile or evidence of the identity of the unavailable board.
The exact schema validator remains authoritative; pin selection cannot bypass it.
Use `generic` with `legacy_1_14_passive` and its original firmware pin for legacy
reproduction. Do not share overlays between different firmware schemas.

Save the printed `Verified release:` path as `RELEASE`. Preserve `schema.json`,
`packages.txt`, `build-platform.txt`, `commit`, build logs, staged firmware inputs
and the installation together. From the same environment:

```bash
bash deployment/cm5/verify.sh build "$RELEASE" modern_px4 "$PX4_COMMIT"
```

Build verification does not require serial devices or start services. It requires
the pinned Agent, ARM64 executables, resolved shared libraries and matching
generated schemas. A failed release keeps its sources/logs and lacks a newly
created `verified` marker. Export the release with permissions and symlinks
preserved, retaining its absolute `/opt/drone/releases/...` layout: colcon overlays
can contain absolute prefixes. Verify the transfer checksum and run build
verification again before any later activation review.

## Configuration and later activation boundary

The environment format is literal `KEY=value`: comments and blank lines are
allowed; shell expansions, quotes, duplicate keys and unknown keys are rejected.
The default empty serial-device setting deliberately requires operator input.
For the candidate, use `DRONE_HARDWARE_PROFILE=h743_v2` and
`PX4_COMPATIBILITY_PROFILE=modern_px4`. Select a dedicated ROS domain and transport.
Choose the device from verified host/container mappings, preferably a stable
operator-managed `/dev/px4` alias. No USB index or UART assignment is inferred.
Build-only validation needs no serial device. Starting an Agent requires the
configured character device and read/write permissions as `drone-runtime`;
`dialout` membership alone does not establish correct LXD UID/GID mapping.

Do not run `update.sh --activate` in this task. Activation starts services and
requires a separately reviewed environment and available hardware evidence.
Offline unit tests use temporary directories and mock services instead.

The journal still publishes the release symlink atomically and rolls interrupted
or failed activation back to the verified predecessor. Incomplete releases are
refused. Rollback does not restore `/etc/drone/drone.env`, root-owned unit files,
the Agent or the recovery helper. Keep their reviewed backups. Cross-profile
rollback requires explicitly restoring the matching environment and controller
firmware provenance before starting anything; mismatches fail closed. Automatic
rollback tests in this change exercise matching-profile configurations.

The Agent and passive stack use `Restart=on-failure`, a 15-second delay and at
most three starts in 300 seconds. Reaching the limit leaves the unit failed;
there is no automatic hotplug restart loop. After diagnosing a later authorized
deployment, an operator must reset the failure and restart explicitly. The stack
only `Wants` the Agent and remains able to report unavailable telemetry when the
Agent is absent. Freshness and passive command interlocks remain mandatory.
