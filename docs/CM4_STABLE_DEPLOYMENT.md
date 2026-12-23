# CM4 Lite passive stable software deployment

Operator runbook for the user-confirmed Waveshare CM4 Lite / Nano-B running
Ubuntu 22.04.5 ARM64 and ROS 2 Humble. These commands were **not executed on
the CM4**. They do not authorize flashing or physical operation. Use only after
the controller has been manually flashed under separate authorization and its
`ver all`/artifact match has been recorded. Keep the controller disconnected
through software staging and activation. Physical flight commands stay disabled.

Read [the migration report](PX4_STABLE_FIRMWARE_MIGRATION.md) first, especially
output 5–8 reassignment and vendor firmware provenance. Directory `deployment/cm5`
is retained for compatibility; its historical CM5/LXD image recipe does not
replace this native CM4 userspace.

## Read-only preflight inspection

Run in a fresh shell, without an existing ROS workspace overlay:

```bash
cat /etc/os-release
uname -m
dpkg --print-architecture
lsblk -o NAME,SIZE,MODEL,TRAN,MOUNTPOINTS
free -h
df -h /opt
systemctl status drone-agent drone-stack --no-pager
systemctl cat drone-agent drone-stack
readlink -f /opt/drone/state/current
cat /etc/drone/drone.env
cat /opt/drone/agent-v2.4.2/agent-build.json
dpkg-query -W ros-humble-fastrtps ros-humble-fastcdr
```

Expect Jammy/ARM64, adequate storage/RAM (build enforces 8 GiB free and 3 GiB
RAM plus swap), Agent v2.4.2 and the existing service/recovery definitions.
Record carrier revision/RAM/boot storage. Do not print unrelated credentials.
No device name is inferred from a TELEM/UART number. Inspect serial ownership
only once the actual device has been established by the carrier documentation.

## Modifying: preserve state and stage a separate checkout

These commands write files and stop/disable units. They preserve the active
workspace `~/ros2_ws/src/drone_project` and do not connect a controller.

```bash
BACKUP="$HOME/drone-before-stable-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -m 700 "$BACKUP"
sudo cp -a /etc/drone "$BACKUP/"
readlink -f /opt/drone/state/current > "$BACKUP/previous-release.txt"
systemctl is-enabled drone-agent drone-stack > "$BACKUP/enabled.txt" || true
systemctl is-active drone-agent drone-stack > "$BACKUP/active.txt" || true
sudo systemctl stop drone-stack drone-agent
sudo systemctl disable drone-stack drone-agent
git clone --branch feature/px4-stable-firmware-compatibility \
  https://github.com/hoangv77/drone_project.git "$HOME/drone-nxt-stable"
cd "$HOME/drone-nxt-stable"
git rev-parse HEAD
```

Compare that revision to the exact delivery commit before building; a branch
name is discovery, not an immutable release pin. Then detach at the reviewed
commit (`DRONE_REVISION` is the full commit from the delivery record):

```bash
git checkout --detach "$DRONE_REVISION"
git status --short
```

Do not run the installer by default on an established installation. It writes
packages, permissions and service units. If provisioning is actually needed,
follow [the installer prerequisites](../deployment/cm5/README.md#install-build-and-select-a-release),
review changes, then run `bash deployment/cm5/install.sh` on prepared Humble.
The installer retains an existing Agent prefix; it does not invent provenance.
Missing `agent-build.json` or incompatible linked DDS libraries blocks this
profile. Preserve the existing prefix and arrange a separately reviewed rebuild
of the same v2.4.2 version rather than forging metadata or upgrading the Agent.

## Modifying: fetch immutable sources and build

These fetches write local Git objects; the build writes a new release and may
install ROS dependencies through rosdep. No deployment service is activated.

```bash
PX4_SOURCE="$HOME/px4-nxt-stable-source"
PX4_MSGS_SOURCE="$HOME/px4-msgs-nxt-stable-source"
PX4_COMMIT=935addf1d6bec6e955b155494a52e7eb4b750eb3
MSGS_COMMIT=df266a085bee25557883dd387efcaee2d837f39c
PROFILE=nxt_dual_px4_1_18_passive
git init "$PX4_SOURCE"
git -C "$PX4_SOURCE" fetch --depth=1 https://github.com/PX4/PX4-Autopilot.git "$PX4_COMMIT"
git init "$PX4_MSGS_SOURCE"
git -C "$PX4_MSGS_SOURCE" fetch --depth=1 https://github.com/PX4/px4_msgs.git "$MSGS_COMMIT"
python3 deployment/cm5/schema.py check-messages "$PX4_MSGS_SOURCE" "$MSGS_COMMIT" --profile "$PROFILE"
python3 deployment/cm5/schema.py check-host-transport --profile "$PROFILE" \
  --agent-prefix /opt/drone/agent-v2.4.2
PYTHONNOUSERSITE=1 bash deployment/cm5/build.sh "$PX4_SOURCE" "$PX4_COMMIT" "$PROFILE"
```

Set `RELEASE` to the exact new `/opt/drone/releases/...` path printed as
`Verified release:`. Do not substitute the previous/current symlink.

Read-only verification of the staged release (may create diagnostic ROS logs):

```bash
bash deployment/cm5/verify.sh build "$RELEASE" "$PROFILE" "$PX4_COMMIT"
```

## Modifying: configure and activate, controller disconnected

Edit only verified settings; installer preserves the existing environment.

```bash
sudoedit /etc/drone/drone.env
```

Set `PX4_COMPATIBILITY_PROFILE=nxt_dual_px4_1_18_passive`. Retain the reviewed
dedicated `ROS_DOMAIN_ID`, configurable `PX4_TRANSPORT`, `PX4_SERIAL_DEVICE`
and `PX4_BAUD_RATE`. Historical 921600 baud is evidence of the old TELEM1 setup,
not proof of the new firmware or CM4 mapping. Do not copy CM5 device-tree/UART
numbers. Leave unverified device mapping unconfigured and stop at build
verification until it is established. Activation requires the Agent to start,
so an empty or missing serial device correctly blocks activation. A confirmed
CM4 UART character device can remain present with the controller disconnected;
confirm its permissions and exclusive ownership first. Do not alter MAVLink
Router or share its serial path.

The next command changes the active release and temporarily starts passive
services to verify it, even if they were initially stopped. Keep physical
transport disconnected. It restores their earlier running state after success.

```bash
bash deployment/cm5/update.sh --activate "$RELEASE"
sudo systemctl stop drone-stack drone-agent
```

Read-only post-activation review:

```bash
readlink -f /opt/drone/state/current
systemctl status drone-agent drone-stack --no-pager
journalctl -u drone-stack -u drone-agent --no-pager -n 100
```

Keep units disabled until a separately authorized passive hardware qualification
establishes wiring, actual firmware identity, domain, port ownership, advancing
typed telemetry, source age, sensor health and zero PX4 input publishers.
Cold boot, disconnect/reconnect and shutdown must be checked on the target;
the outstanding lifecycle failure cannot be waived by successful telemetry.

## Modifying: rollback software with matching firmware

Keep the controller disconnected. Restore the exact saved environment and
select the recorded previous release only when its firmware/profile pairing
matches the planned controller rollback. No firmware flashing command is
provided here.

```bash
sudo systemctl stop drone-stack drone-agent
sudo systemctl disable drone-stack drone-agent
sudo cp -a "$BACKUP/drone/drone.env" /etc/drone/drone.env
PREVIOUS_RELEASE=$(cat "$BACKUP/previous-release.txt")
bash "$PREVIOUS_RELEASE/source/deployment/cm5/verify.sh" build \
  "$PREVIOUS_RELEASE" legacy_1_14_passive \
  4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c
bash "$PREVIOUS_RELEASE/source/deployment/cm5/update.sh" --activate "$PREVIOUS_RELEASE"
sudo systemctl stop drone-stack drone-agent
```

Use this legacy example only if the preserved previous release is verified
legacy; otherwise use its recorded exact profile and firmware pin. Never change
the manifest to fit. Restore prior enable/start states only after matching
firmware, transport and bench authorization are established. Preserve failed
release directories, deployment journal and logs for diagnosis.
