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
    local file=/etc/drone/drone.env profile_xml
    unset PX4_COMPATIBILITY_PROFILE PX4_TRANSPORT ROS_DOMAIN_ID
    [[ -r $file ]] || die "Missing $file. Run install.sh and configure the transport."
    set -a
    . "$file"
    set +a
    case ${PX4_COMPATIBILITY_PROFILE:-} in modern_px4|legacy_1_14_passive) ;;
        *) die "Set explicit PX4_COMPATIBILITY_PROFILE=modern_px4 or legacy_1_14_passive in $file." ;;
    esac
    [[ ${ROS_DOMAIN_ID:-} =~ ^(0|[1-9][0-9]?)$ ]] || die "ROS_DOMAIN_ID must be 0–99."
    export ROS_DOMAIN_ID RMW_IMPLEMENTATION=rmw_fastrtps_cpp
    if [[ $PX4_COMPATIBILITY_PROFILE == legacy_1_14_passive ]]; then
        [[ $ROS_DOMAIN_ID == 0 ]] || die "The legacy PX4 participant requires explicit ROS_DOMAIN_ID=0."
        [[ ${PX4_TRANSPORT:-} == serial || ${PX4_TRANSPORT:-} == usb ]] ||
            die "The legacy CM5 runtime requires a serial or USB XRCE link."
        profile_xml=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config/fastdds-legacy.xml
        [[ -r $profile_xml ]] || die "Missing release DDS profile: $profile_xml"
        export ROS_LOCALHOST_ONLY=0 SKIP_DEFAULT_XML=1 FASTDDS_BUILTIN_TRANSPORTS=UDPv4
        unset FASTDDS_DEFAULT_PROFILES_FILE FASTDDS_ENVIRONMENT_FILE ROS_DISCOVERY_SERVER
        unset ROS_SUPER_CLIENT XRCE_DOMAIN_ID_OVERRIDE RMW_FASTRTPS_USE_QOS_FROM_XML
        if [[ ${1:-} == agent ]]; then
            # PX4's XRCE participant creation supplies its own RTPS attributes.
            unset FASTRTPS_DEFAULT_PROFILES_FILE
        else
            export FASTRTPS_DEFAULT_PROFILES_FILE=$profile_xml
        fi
    else
        [[ $ROS_DOMAIN_ID != 0 ]] || die "Use a nonzero DDS domain for modern_px4."
        [[ -r /etc/drone/fastdds.xml ]] || die "Missing the Fast DDS loopback profile."
        export ROS_LOCALHOST_ONLY=1 FASTRTPS_DEFAULT_PROFILES_FILE=/etc/drone/fastdds.xml
    fi
}
require_serial_config() {
    [[ ${PX4_SERIAL_DEVICE:-} == /dev/* && -c $PX4_SERIAL_DEVICE ]] ||
        die "Serial device missing: ${PX4_SERIAL_DEVICE:-}"
    [[ ${PX4_BAUD_RATE:-} =~ ^[1-9][0-9]{2,6}$ ]] || die "Invalid PX4_BAUD_RATE."
}
require_legacy_network() {
    [[ $PX4_COMPATIBILITY_PROFILE == legacy_1_14_passive ]] || return 0
    ip -o link show | awk '
        NR == 1 && $2 == "lo:" {
            count = split($3, flags, /[<,>]/)
            for (i = 1; i <= count; i++) present[flags[i]] = 1
        }
        END { exit !(NR == 1 && present["LOOPBACK"] && present["UP"] && present["MULTICAST"]) }
    ' || die "Legacy DDS requires only loopback, up with multicast enabled."
    ip -4 -o addr show dev lo | awk '$4 == "127.0.0.1/8" { found=1 } END { exit !found }' ||
        die "Legacy DDS requires 127.0.0.1/8 on loopback."
}
legacy_unit_pid() {
    local pid
    pid=$(systemctl show -p MainPID --value "$1") || return 1
    [[ $pid =~ ^[1-9][0-9]*$ ]] || return 1
    printf '%s\n' "$pid"
}
check_runtime_units() {
    local unit network temporary
    if [[ $PX4_COMPATIBILITY_PROFILE == legacy_1_14_passive ]]; then
        [[ $(systemctl show -p PrivateNetwork --value drone-dds-net) == yes ]] ||
            die "Install and load the Phase 7B private network anchor."
    fi
    for unit in drone-agent drone-stack; do
        network=" $(systemctl show -p JoinsNamespaceOf --value "$unit") "
        if [[ $PX4_COMPATIBILITY_PROFILE == legacy_1_14_passive ]]; then
            [[ $(systemctl show -p PrivateNetwork --value "$unit") == yes &&
               $network == ' drone-dds-net.service ' &&
               " $(systemctl show -p BindsTo --value "$unit") " == *' drone-dds-net.service '* &&
               " $(systemctl show -p After --value "$unit") " == *' drone-dds-net.service '* ]] ||
                die "Install the Phase 7B legacy DDS drop-in for $unit and reload systemd."
            if [[ $unit == drone-stack ]]; then
                [[ $(systemctl show -p PrivateTmp --value "$unit") == yes &&
                   $(systemctl show -p ProtectSystem --value "$unit") == strict &&
                   $(systemctl show -p ProtectHome --value "$unit") == yes ]] ||
                    die "Keep PrivateTmp=yes, ProtectSystem=strict and ProtectHome=yes for drone-stack."
                temporary=" $(systemctl show -p Environment --value "$unit") "
                [[ $(systemctl show -p RuntimeDirectory --value "$unit") == drone-stack-tmp &&
                   $(systemctl show -p RuntimeDirectoryMode --value "$unit") == 0700 &&
                   $temporary == *' TMPDIR=/run/drone-stack-tmp '* ]] ||
                    die "Install the Phase 7B stack temporary-directory drop-in and reload systemd."
            fi
        else
            [[ $network != *' drone-dds-net.service '* ]] ||
                die "Remove the Phase 7B legacy DDS drop-in before modern_px4 deployment."
        fi
    done
}
require_legacy_namespace() {
    require_legacy_network
    [[ $PX4_COMPATIBILITY_PROFILE == legacy_1_14_passive ]] || return 0
    local current pid unit
    current=$(readlink /proc/self/ns/net)
    for unit in "$@"; do
        pid=$(legacy_unit_pid "$unit") || die "No running process for $unit."
        [[ $current == "$(sudo readlink "/proc/$pid/ns/net")" ]] ||
            die "$unit is outside the verifier's network namespace."
    done
}
# Preserve existing operator configuration. Unit files also require comparison.
install_default() {
    if ! sudo test -e "$2"; then
        sudo install -m 0644 "$1" "$2"
    fi
}
