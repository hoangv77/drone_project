# Phase 7B CM5 transport validation

The candidate is for a propeller-free, telemetry-only bench. It uses the custom PX4 1.14.3 firmware already on the controller, `legacy_1_14_passive`, TELEM1 at 921600 baud through `/dev/px4`, and ROS 2 Humble in the `drone-ros2` Jammy ARM64 LXD instance. Keep the controller configuration and firmware as found.

## Evidence and configuration audit

| Finding | Confidence and implication |
| --- | --- |
| Production domain 42 could not discover PX4. Domain 0 discovered nine output writers with default transports. The XRCE debug follow-up records `UXRCE_DDS_DOM_ID=0`. | Confirmed discovery failure. PX4 supplies the participant domain in XRCE. An Agent's ROS environment does not override the concrete domain supplied by the client. |
| On domain 0, either `ROS_LOCALHOST_ONLY=1` or the deployed loopback whitelist hid the existing Agent's writers. | Confirmed for the manually running Agent in the multi-interface LXD namespace. Loopback-only readers and the Agent's effective locators were incompatible in that experiment. Agent locators were not captured. |
| With default transports, the reader matched a writer but received no raw or typed status callbacks. The manual Agent owned `/dev/px4` and linked Fast DDS 2.6.12 and Fast CDR 1.0.29. | Confirmed failure at sample delivery. Agent process-wide read counts grew by 179,614 bytes in about three seconds. The counters do not attribute every byte to UART. |
| A subscriber-only UDPv4 profile with builtins disabled and no whitelist delivered typed status, attitude, local position, and sensor-combined samples. All four one-shot echoes exited zero. | Confirmed sample delivery through that physical UART, XRCE, and firmware-derived schema path. Subscriber transport and locator handling are the leading explanation for the sample failure. SHM selection is plausible. The test did not isolate a specific transport or locator cause or exercise the production units. |
| GPS writer absent, `xy_valid=false`, `z_valid=true`, `heading_good_for_control=false`, `dead_reckoning=true`, `pre_flight_checks_pass=false`. | Separate telemetry/readiness blockers. The pinned GPS writer is created after the first matching uORB update. Missing output and invalid estimator values must remain visible. |

Historical evidence is in the [XRCE diagnostics branch](https://github.com/hoangv77/drone_project/blob/docs/cm5-xrce-debug/docs/qa/cm5-xrce-debug.md) and [CM5 validation branch](https://github.com/hoangv77/drone_project/blob/docs/cm5-phase7-validation/docs/qa/cm5-phase7-validation.md). The later UDP-only result and process counters were supplied separately.

PX4 chooses the participant domain and supplies participant attributes. Agent v2.4.2 applies the XRCE XML attributes when creating the participant, so a default ROS profile file alone cannot enforce the Agent's transport. For legacy, `run.sh` gives the Agent `FASTDDS_BUILTIN_TRANSPORTS=UDPv4` with default profile-file lookup disabled. The ROS stack and verifier use the release's explicit UDPv4-only XML. Humble's `ROS_LOCALHOST_ONLY=1` adds independent loopback UDP and SHM transports to the participant, so the legacy runtime explicitly uses `ROS_LOCALHOST_ONLY=0`. Fast DDS 2.6.12 supports the Agent's environment selector when the PX4-supplied participant uses builtins. [Agent participant source](https://github.com/eProsima/Micro-XRCE-DDS-Agent/blob/v2.4.2/src/cpp/middleware/fastdds/FastDDSEntities.cpp) · [Fast DDS 2.6.12 transport source](https://github.com/eProsima/Fast-DDS/blob/v2.6.12/src/cpp/rtps/participant/RTPSParticipantImpl.cpp) · [Humble RMW participant source](https://github.com/ros2/rmw_fastrtps/blob/humble/rmw_fastrtps_shared_cpp/src/participant.cpp)

The two legacy services join a dedicated, loopback-only systemd network namespace inside LXD. There is no NIC or bridge in that namespace. Only approved local processes should enter it. Both services reject a legacy launch if any non-loopback interface is visible. The namespace anchor survives individual Agent and stack restarts. The modern profile retains its existing local-only XML and a nonzero DDS domain, with no legacy drop-ins. The onboard launch, firmware ABI, command restrictions, safety and mission policies are inherited from the verified release.

A controlled follow-up can keep the same Agent, PX4, QoS, schema, domain, and namespace while comparing three reader processes sequentially: default builtins, built-in UDPv4 only, then custom UDPv4 with and without a whitelist. Keep `ROS_LOCALHOST_ONLY=0` during that comparison and record discovery, matched publishers, typed counts and source timestamps. Test `ROS_LOCALHOST_ONLY=1` separately. For locator differences the comparison needs a multi-interface **isolated lab** namespace. Use an approved bounded packet capture to confirm SPDP/SEDP locators and RTPS user data if the simpler comparisons disagree. Agent builtins can be compared in a separate bench window with one Agent and fixed subscriber settings. Preserve failures and variances across repeats.

## CM5 service startup and temporary files

Activation of `48e0d1e895e2b7f818ddd437277fa7b8c02c15a2` reached the
supervised ROS 2 launch, which failed while creating temporary parameter
files with `OSError: No usable temporary directory found in ['/tmp',
'/var/tmp', '/usr/tmp', '/']`. The activation rollback succeeded. Disk
capacity, inodes, and normal `/tmp` permissions were healthy.

On the CM5, a transient service could write temporary files with
`PrivateTmp=yes`, `ProtectSystem=strict`, and `ProtectHome=yes`. Adding
`PrivateNetwork=yes`, `JoinsNamespaceOf=drone-dds-net.service`, and
`ReadWritePaths=/opt/drone/state` reproduced a read-only mount error
(`EROFS`). Adding `/tmp` and `/var/tmp` to `ReadWritePaths` made both
writable. The experiment isolates the failure to the combined systemd
sandbox on this target. The individual setting or mount operation that
produces the read-only view has not been isolated.

A stack-only `ReadWritePaths=/tmp` probe under Jammy systemd 249 exposed
the system manager's `/tmp` inside the joined service despite
`PrivateTmp=yes`. The revised legacy stack drop-in uses a narrower
write location. Systemd creates `/run/drone-stack-tmp` for
`drone-runtime` with mode `0700`, makes it writable under
`ProtectSystem=strict`, and removes it when the service stops.
`TMPDIR` sends Python's launch parameter files there. Keep `TMPDIR`
under the stack unit's control. An assignment in
`/etc/drone/drone.env` takes precedence over the unit's environment.
[systemd.exec options](https://www.freedesktop.org/software/systemd/man/249/systemd.exec.html)

## Prepare on the CM5

The fetch, source verification, package inspection, and build preparation below leave the running Agent and service selection alone. Use a provisioned build environment. A build may ask rosdep to install missing packages. Review any package changes first if the container is serving an existing deployment.

From the CM5 host, enter the existing Ubuntu 22.04 container. Substitute the login name if it differs.

```bash
sudo lxc exec drone-ros2 -- sudo -iu ubuntu
cd "$HOME/drone_project"
BRANCH=codex/phase7b-cm5-dds-transport
git fetch --no-tags origin "refs/heads/$BRANCH"
CANDIDATE_COMMIT=$(git rev-parse 'FETCH_HEAD^{commit}')
git show -s --format='%H %s' "$CANDIDATE_COMMIT"
WORKTREE="$HOME/drone-phase7b-validation-${CANDIDATE_COMMIT:0:12}"
git worktree add --detach "$WORKTREE" "$CANDIDATE_COMMIT"
cd "$WORKTREE"

PROFILE=legacy_1_14_passive
PX4_COMMIT=4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c
PX4_SOURCE="$HOME/px4-firmware-source"
# Reuse the exact vendor clone. If it is missing, create it with this command.
test -d "$PX4_SOURCE" || git clone --no-checkout \
  https://github.com/Minderring/PX4-Autopilot.git "$PX4_SOURCE"
git -C "$PX4_SOURCE" fetch origin "$PX4_COMMIT"
git -C "$PX4_SOURCE" cat-file -t "$PX4_COMMIT"

uname -m
dpkg --print-architecture
dpkg-query -W ros-humble-fastrtps ros-humble-fastcdr ros-humble-rmw-fastrtps-cpp iproute2 psmisc
systemctl show drone-agent drone-stack -p MainPID -p ActiveState -p UnitFileState
ps -C MicroXRCEAgent -o pid,user,args
sudo fuser -v /dev/px4
# Ensure the existing build's optional vision selection is retained.
if test -f /opt/drone/state/current/vision.enabled; then export DRONE_WITH_VISION=1; fi
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s deployment/cm5/tests -v
bash deployment/cm5/build.sh "$PX4_SOURCE" "$PX4_COMMIT" "$PROFILE"
# Set RELEASE to the exact 'Verified release' path printed by build.sh.
RELEASE=/opt/drone/releases/REPLACE_WITH_VERIFIED_RELEASE
SCRIPTS="$RELEASE/source/deployment/cm5"
bash "$SCRIPTS/verify.sh" build "$RELEASE" "$PROFILE" "$PX4_COMMIT"
python3 "$SCRIPTS/health.py" config "$SCRIPTS/config/fastdds-legacy.xml"
```

Record the controller's firmware identity, domain, and XRCE status from the existing console using `ver all`, `param show UXRCE_DDS_DOM_ID`, and `uxrce_dds_client status`. Check clock synchronization. Compare the review SHA with `CANDIDATE_COMMIT`. The legacy build should verify 184 schemas. Check the Agent's binding with `ldd /opt/drone/agent-v2.4.2/bin/MicroXRCEAgent` after sourcing Humble.

## Approved bench validation and activation

These steps require an operator-approved maintenance window. Keep the controller disarmed and propellers removed. Record the prior release and service enablement/running states. If an existing manual Agent owns `/dev/px4`, coordinate with its owner to stop that process before starting the candidate Agent. Never probe by opening the serial node from a second process. If the device can also be opened from the LXD host, check the corresponding host device there too.

First run the isolated startup regression from the revised worktree after
the runtime account and state directory are provisioned. It starts a
disposable namespace anchor and probe under the system manager. The
probe joins that namespace as `drone-runtime`, writes and reads a
temporary YAML file in its mode-`0700` runtime directory, and checks that
the manager's `/tmp` and system filesystem remain protected. It does not open the serial device
or start the deployed Agent or stack.

```bash
cd "$WORKTREE"
sudo env CM5_TEST_SYSTEMD_TMP=1 PYTHONDONTWRITEBYTECODE=1 \
  /usr/bin/python3 -m unittest discover -s deployment/cm5/tests -p test_systemd.py -v
```

If the initial Phase 7B network units are already installed, keep those
units and the current environment. During the approved window, review
and add the single new drop-in, reload systemd, and check the effective
settings. Existing custom versions of the drop-in require review before
replacement.

```bash
TMP_DROPIN=/etc/systemd/system/drone-stack.service.d/phase7b-stack-tmp.conf
if sudo test -e "$TMP_DROPIN"; then
  sudo diff -u "$TMP_DROPIN" "$SCRIPTS/systemd/legacy/phase7b-stack-tmp.conf"
else
  sudo install -m 0644 "$SCRIPTS/systemd/legacy/phase7b-stack-tmp.conf" "$TMP_DROPIN"
fi
# Continue only if the file matches the candidate.
sudo systemctl daemon-reload
systemctl show drone-stack -p PrivateTmp -p ProtectSystem -p ProtectHome \
  -p RuntimeDirectory -p RuntimeDirectoryMode -p ReadWritePaths
bash "$SCRIPTS/verify.sh" config "$RELEASE" "$PROFILE"
```

Before continuing the upgrade, record the previous release and service
states. Coordinate the stop with the operator as described above.

```bash
PREVIOUS_RELEASE=$(readlink -e /opt/drone/state/current || true)
systemctl show drone-agent drone-stack -p ActiveState -p UnitFileState
sudo systemctl stop drone-stack drone-agent
sudo fuser -v /dev/px4   # Confirm the device is free.
```

Resume at `sudo systemctl start drone-dds-net` in the block below. A
release-only rollback can keep the compatible stack drop-in. Remove it along with the network drop-ins only when undoing
the full Phase 7B systemd migration.

The migration commands assume the original Phase 8.5 units/helper already exist and the Phase 7B paths are new. Review any existing Phase 7B files separately and preserve operator drop-ins. Use the full `install.sh` only for a separately reviewed fresh install, or if its dependencies and existing units require that procedure.

```bash
PREVIOUS_RELEASE=$(readlink -e /opt/drone/state/current || true)
sudo cat /opt/drone/state/activation.json  # If present, confirm selection matches the journal.
systemctl show drone-agent drone-stack -p ActiveState -p UnitFileState
BACKUP=$(sudo mktemp -d /var/backups/drone-phase7b.XXXXXXXX)
sudo cp -a /etc/drone/drone.env "$BACKUP/drone.env"
sudo systemctl stop drone-stack drone-agent
sudo fuser -v /dev/px4   # Continue only after confirming no process owns the serial device.
sudoedit /etc/drone/drone.env
# Required assignments for this controller, retaining unrelated settings:
# PX4_COMPATIBILITY_PROFILE=legacy_1_14_passive
# PX4_TRANSPORT=serial
# PX4_SERIAL_DEVICE=/dev/px4
# PX4_BAUD_RATE=921600
# ROS_DOMAIN_ID=0

for unit_file in /etc/systemd/system/drone-dds-net.service \
  /etc/systemd/system/{drone-agent,drone-stack}.service.d/phase7b-network.conf \
  /etc/systemd/system/drone-stack.service.d/phase7b-stack-tmp.conf; do
  sudo test ! -e "$unit_file" || { printf 'Review existing %s\n' "$unit_file"; break; }
done
# Continue only if all four paths were absent.
sudo install -m 0644 "$SCRIPTS/systemd/legacy/drone-dds-net.service" /etc/systemd/system/
for unit in drone-agent drone-stack; do
  sudo install -d -m 0755 "/etc/systemd/system/$unit.service.d"
  sudo install -m 0644 "$SCRIPTS/systemd/legacy/phase7b-network.conf" "/etc/systemd/system/$unit.service.d/"
done
sudo install -m 0644 "$SCRIPTS/systemd/legacy/phase7b-stack-tmp.conf" \
  /etc/systemd/system/drone-stack.service.d/
sudo systemctl daemon-reload
bash "$SCRIPTS/verify.sh" config "$RELEASE" "$PROFILE"
sudo systemctl start drone-dds-net

dds() {
  local pid
  pid=$(systemctl show -p MainPID --value drone-dds-net) || return
  [[ $pid =~ ^[1-9][0-9]*$ ]] || return 1
  sudo /usr/bin/nsenter --target "$pid" --net -- /usr/bin/setpriv \
    --reuid "$(id -u)" --regid "$(id -g)" --init-groups \
    /usr/bin/env HOME="$HOME" USER="$(id -un)" "$@"
}
dds ip -br addr
dds ip -4 route
readlink /proc/self/ns/net
dds readlink /proc/self/ns/net
```

Expect only `lo` with IPv4 loopback, a multicast route on `lo`, and a namespace ID different from the container shell. Stop here if the checks fail. Retain the LXD/systemd failure as evidence and investigate namespace support before using domain 0.

For a smoke test before changing release selection, start a single foreground Agent as `drone-runtime` from the candidate release. The systemd Agent and any prior manual Agent must still be stopped. Run from the same shell setup:

```bash
anchor=$(systemctl show -p MainPID --value drone-dds-net)
# Leave this in the foreground. Stop it with Ctrl-C after the sample probe.
sudo /usr/bin/nsenter --target "$anchor" --net -- /usr/sbin/runuser -u drone-runtime -- \
  /bin/bash "$SCRIPTS/run.sh" agent
```

In a second container shell, set `RELEASE`, `SCRIPTS`, and re-declare `dds` as above. The probe only subscribes.

```bash
dds bash -euo pipefail -c '
    . "$1/lib.sh"
    load_runtime_config
    require_legacy_namespace drone-dds-net
    source_ros
    source_overlay "$2"
    python3 "$1/health.py" samples "$PX4_COMPATIBILITY_PROFILE"
' _ "$SCRIPTS" "$RELEASE"
```

Require a single discovered writer and two recently received, increasing, typed source timestamps on each of the four streams. Stop the foreground Agent and recheck ownership before activation. A transport pass permits the approved bench trial below. Full hardware verification and operator approval are required for production.

```bash
sudo fuser -v /dev/px4
dds bash "$SCRIPTS/update.sh" --activate "$RELEASE"
# The updater retains the original running states. Start the bench stack if it was stopped.
sudo systemctl start drone-stack
sudo systemctl restart drone-agent drone-stack
sudo stat -c '%U %a %n' /run/drone-stack-tmp    # Expect drone-runtime 700.
systemctl show drone-agent drone-stack -p ActiveState -p NRestarts
dds bash "$SCRIPTS/verify.sh" transport "$RELEASE" "$PROFILE"
systemctl show drone-agent drone-stack -p ActiveState -p NRestarts
dds bash "$SCRIPTS/verify.sh" hardware "$RELEASE" "$PROFILE" "$PX4_COMMIT"
sudo journalctl -b --no-pager -u drone-dds-net -u drone-agent -u drone-stack -n 100
```

Legacy uses a separate build and `--activate` because the private DDS namespace
has no route to GitHub. Run fetches and builds from the ordinary container shell.
After activation, review the stack journal for successful node startup
and compare service restart counts across the transport check. Any new
temporary-file error or restart requires investigation before proceeding.
The activation transaction checks the candidate config, then requires the actual typed streams, streaming onboard state/safety/mission topics, read-only and monitor-only parameters, disarmed status, blocked legacy permissions, and zero observed `/fmu/in/` publishers. Full hardware verification additionally requires profile freshness, including GPS, odometry, and failsafe flags. Capture both results. With no native GPS samples, full hardware verification is expected to fail. Dedicated GNSS installation remains unconfirmed. Validity flags, battery/landing availability and preflight blockers must reflect the real sources. A failed gate blocks production activation. Repeat the transport and hardware checks after approved reconnect, restart, and reboot, and verify that default domain 0 participants outside the namespace cannot see the candidate graph. Keep enabled service state unchanged until separately approved.

## Rollback

The updater journals prepare, switch, and verification and restores the previous verified selection on a failed candidate check. A same-configuration Phase 7B rollback reuses the preserved release and can be performed with its own updater:

```bash
PREVIOUS_SCRIPTS="$PREVIOUS_RELEASE/source/deployment/cm5"
dds bash "$PREVIOUS_SCRIPTS/update.sh" --activate "$PREVIOUS_RELEASE"
dds bash "$PREVIOUS_SCRIPTS/verify.sh" transport "$PREVIOUS_RELEASE" "$PROFILE"
```

For the first migration, restore the backed-up environment and remove the four **new** unit files. Do this with both services stopped. This also handles an automatic rollback that already restored the old symlink but left the migration files in place.

```bash
sudo systemctl stop drone-stack drone-agent drone-dds-net
sudo cp -a "$BACKUP/drone.env" /etc/drone/drone.env
sudo rm /etc/systemd/system/drone-dds-net.service \
  /etc/systemd/system/{drone-agent,drone-stack}.service.d/phase7b-network.conf \
  /etc/systemd/system/drone-stack.service.d/phase7b-stack-tmp.conf
sudo systemctl daemon-reload
readlink -e /opt/drone/state/current
# With a recorded previous verified release, restore it if the journal still selects the candidate.
if [[ -n $PREVIOUS_RELEASE ]]; then
  PREVIOUS_SCRIPTS="$PREVIOUS_RELEASE/source/deployment/cm5"
  if [[ $(readlink -e /opt/drone/state/current) != "$PREVIOUS_RELEASE" ]]; then
    bash "$PREVIOUS_SCRIPTS/update.sh" --activate "$PREVIOUS_RELEASE"
  fi
fi
# If both units were running before migration and the serial device is free:
# sudo systemctl start drone-stack
# bash "$PREVIOUS_SCRIPTS/verify.sh" passive "$PREVIOUS_RELEASE" "$PROFILE"
```

Use the previous updater command only when a previous runtime-verified release exists, and only when the journal has not already restored it. If there was no previous verified release, leave both units stopped and use the [recovery procedure](../../docs/qa/phase8_5/DEPLOYMENT_RECOVERY.md) to reconcile the journal. Keep the previous release's own verification results as the rollback baseline. A pre-Phase 7B passive check does not establish hardware data delivery.

## Software verification

- Mac deployment tests reported 9 passes and 22 skips. The isolated ARM64 Jammy container on the Mac reported 27 passes and 4 skips, including passing activation and rollback fixtures. The remaining skips need firmware repositories, a matching ROS overlay, or a running systemd user manager.
- Independent ROS 2 Humble processes exchanged three ordered typed samples with the candidate profile in a loopback-only Linux container using Fast DDS 2.6.12 and Fast CDR 1.0.29. A second reader also received three samples with builtins disabled via the environment, which confirms the explicit custom transport loaded. The test used a synthetic ROS topic and no XRCE Agent or serial device.
- The temporary-directory follow-up passed the real namespace regression on
  ARM64 Jammy with systemd 249 in an offline container. It also passed
  effective unit configuration verification with the repository drop-ins
  loaded. The later physical operator session verified activation and live launch parameter files in the stack runtime directory.
- Shell and unit syntax checks passed. Physical managed transport and a controlled restart passed in the recorded operator session. [Acceptance record](../../docs/qa/cm5_firmware_audit/PHASE7B_ACCEPTANCE.md)

## Remaining release gates

Automatic cold boot, physical UART disconnect/reconnect, power-cut recovery and sustained monitoring remain pending. Capture single Agent serial ownership, device/library provenance and on-target recovery evidence under the approved operator procedure. Full hardware freshness remains open, including GNSS and navigation prerequisites. Legacy battery and landing evidence remains unavailable over DDS. Physical flight and Throw Launch remain outside this phase. [Release gates](../../docs/qa/phase8_5/RELEASE_GATES.md)
