#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/lib.sh"

[[ $# == 3 ]] || die "Usage: bash build.sh PX4_SOURCE_REPO FULL_PX4_COMMIT COMPATIBILITY_PROFILE"
case $3 in modern_px4|legacy_1_14_passive) ;; *) die "Unknown compatibility profile: $3";; esac
require_platform
umask 022
need git colcon rosdep cmake flock sudo ldd readelf sha256sum
[[ ${DRONE_OFFLINE:-0} == 0 || ${DRONE_OFFLINE:-0} == 1 ]] || die "DRONE_OFFLINE must be 0 or 1."
case ${DRONE_HARDWARE_PROFILE:-generic} in generic|h743_v2) ;; *) die "Unknown hardware profile.";; esac
[[ -w /opt/drone/releases ]] || die "Run install.sh as this operator first."
exec 9< /opt/drone
flock -n 9 || die "Another install, build or update is running."
require_resources /opt/drone/releases
source_ros
require_dds_abi
require_agent
repo=$(git -C "$here" rev-parse --show-toplevel)
[[ -z $(git -C "$repo" status --porcelain) ]] || die "Commit or set aside local changes before building."
commit=$(git -C "$repo" rev-parse HEAD)
release=$(mktemp -d "/opt/drone/releases/$commit.XXXXXXXX")
trap 'printf "Build failed; logs and sources retained in %s\n" "$release" >&2' ERR
chmod 0755 "$release"
mkdir "$release/source"
git -C "$repo" archive "$commit" | tar -xf - -C "$release/source"
printf '%s\n' "$commit" > "$release/commit"
scripts=$release/source/deployment/cm5
packages=$release/source/drone_project
python3 "$scripts/schema.py" prepare "$release" "$1" "$2" --profile "$3"
PYTHONPATH="$scripts" python3 -c 'import sys; from runtime_config import check_release; check_release(*sys.argv[1:])' \
    "$release" "${DRONE_HARDWARE_PROFILE:-generic}" "$3" "$2"
dpkg-query -W -f='${Package}=${Version} ${Architecture}\n' > "$release/packages.txt"
uname -a > "$release/build-platform.txt"
paths=("$release/px4_msgs" "$packages/px4_interface_node" "$packages/safety_monitor"
       "$packages/state_machine_manager")
if [[ ${DRONE_WITH_VISION:-0} == 1 ]]; then
    paths+=("$packages/vision")
    touch "$release/vision.enabled"
fi
if [[ ${DRONE_OFFLINE:-0} == 1 ]]; then
    rosdep check --from-paths "${paths[@]}" --ignore-src --rosdistro humble
else
    rosdep install --from-paths "${paths[@]}" --ignore-src --rosdistro humble -y
fi
export CMAKE_BUILD_PARALLEL_LEVEL=1 MAKEFLAGS=-j1
cd "$release"
colcon --log-base log build --base-paths "${paths[@]}" \
    --merge-install --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release \
    -DPX4_COMPATIBILITY_PROFILE="$3"
bash "$scripts/verify.sh" build "$release" "$3" "$2"
touch "$release/verified"
printf 'Verified release: %s\n' "$release"
