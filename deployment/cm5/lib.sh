# Shared by deployment entry points.
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
need() {
    for command in "$@"; do
        command -v "$command" >/dev/null || die "Missing $command. Run install.sh first."
    done
}
require_platform() {
    local ID VERSION_ID
    . /etc/os-release
    [[ $ID == ubuntu && $VERSION_ID == 22.04 ]] || die "Expected Ubuntu 22.04 userspace (native or container)."
    [[ $(uname -m) == aarch64 && $(dpkg --print-architecture) == arm64 ]] ||
        die "Expected ARM64 kernel and Ubuntu userspace."
}
require_resources() {
    local free memory
    free=$(df -Pk "$1" | awk 'NR == 2 {print $4}')
    memory=$(awk '/^(MemTotal|SwapTotal):/ {sum += $2} END {print sum}' /proc/meminfo)
    (( free >= 8 * 1024 * 1024 )) || die "Need 8 GiB free in $1."
    (( memory >= 3 * 1024 * 1024 )) || die "Need 3 GiB RAM plus swap. Prefer at least 4 GB RAM."
}
source_ros() {
    [[ -r /opt/ros/humble/setup.bash ]] || die "ROS 2 Humble is missing."
    unset AMENT_PREFIX_PATH COLCON_PREFIX_PATH CMAKE_PREFIX_PATH PYTHONPATH LD_LIBRARY_PATH
    unset ROS_DISTRO ROS_VERSION ROS_PYTHON_VERSION
    set +u
    . /opt/ros/humble/setup.bash
    set -u
}
source_overlay() {
    [[ -r $1/install/local_setup.bash ]] || die "No installed overlay at $1."
    set +u
    . "$1/install/local_setup.bash"
    set -u
}
load_runtime_config() {
    # The operator-owned file uses assignments compatible with both bash and systemd.
    local file=/etc/drone/drone.env
    [[ -r $file ]] || die "Missing $file. Run install.sh and configure the transport."
    local assignments
    assignments=$(python3 "$here/runtime_config.py" "$file") || die "Invalid runtime configuration."
    # Only the validated parser's shell-quoted exports are evaluated.
    eval "$assignments"
    case ${PX4_COMPATIBILITY_PROFILE:-} in modern_px4|legacy_1_14_passive) ;;
        *) die "Set explicit PX4_COMPATIBILITY_PROFILE=modern_px4 or legacy_1_14_passive in $file." ;;
    esac
    [[ ${ROS_DOMAIN_ID:-} =~ ^(0|[1-9][0-9]?)$ ]] || die "ROS_DOMAIN_ID must be 0–99."
    [[ -r /etc/drone/fastdds.xml ]] || die "Missing the Fast DDS loopback profile."
    export ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
    export FASTRTPS_DEFAULT_PROFILES_FILE=/etc/drone/fastdds.xml
}
require_dds_abi() {
    local version
    version=$(dpkg-query -W -f='${Version}' ros-humble-fastrtps) || die "Missing Humble Fast DDS."
    [[ $version =~ ^([0-9]+:)?2\.6\. ]] || die "Humble requires Fast DDS 2.6.x; found $version."
    version=$(dpkg-query -W -f='${Version}' ros-humble-fastcdr) || die "Missing Humble Fast CDR."
    [[ $version =~ ^([0-9]+:)?1\. ]] || die "Humble requires Fast CDR 1.x; found $version."
}
# ldd is used only on trusted binaries built by this release pipeline.
require_libraries() {
    local dependencies
    dependencies=$(ldd "$1" 2>&1) || die "Cannot resolve shared libraries for $1: $dependencies"
    [[ $dependencies != *'not found'* ]] || die "Missing shared libraries for $1: $dependencies"
}
require_agent() {
    local prefix=/opt/drone/agent-v2.4.2
    [[ -x $prefix/bin/MicroXRCEAgent ]] || die "Agent missing at $prefix. Run install.sh."
    [[ -r $prefix/source.commit && $(cat "$prefix/source.commit") == 57d086216d01ec43121845d385894a25987f8a2c ]] ||
        die "Agent provenance missing or wrong; reinstall the pinned v2.4.2 Agent."
    (cd "$prefix" && sha256sum --status -c binary.sha256) || die "Agent binary integrity check failed."
    require_libraries "$prefix/bin/MicroXRCEAgent"
}
# Preserve existing operator configuration. Unit files also require comparison.
install_default() {
    if ! sudo test -e "$2"; then
        sudo install -m 0644 "$1" "$2"
    fi
}
