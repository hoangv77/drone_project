#!/usr/bin/env bash
set -eo pipefail
# Run as an ordinary Linux user. This never opens a serial device or publishes
# a flight command; the observer independently verifies network isolation.
if [[ $# -lt 7 ]]; then
  echo 'Usage: passive_baseline.sh BASELINE PX4 AGENT_SOURCE AGENT OVERLAY NEW_OUTPUT [--receipt FILE | --diagnostic-existing-build] [--seconds N]' >&2
  exit 2
fi
if [[ ${H743_SITL_NETNS:-0} != 1 ]]; then
  [[ $(id -u) != 0 ]] || { echo 'Start as an unprivileged user' >&2; exit 2; }
  exec unshare --user --map-root-user --net env H743_SITL_NETNS=1 bash "$0" "$@"
fi
ip link set lo up multicast on
tools=$(cd "$(dirname "$0")" && pwd)
baseline=$1; px4=$2; agent_source=$3; agent=$4; overlay=$5; output=$6
shift 6
[[ -f "$overlay/local_setup.bash" ]] || { echo 'Matching ROS overlay is missing' >&2; exit 2; }
source /opt/ros/humble/setup.bash
source "$overlay/local_setup.bash"
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-87}
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp PYTHONNOUSERSITE=1
export GZ_IP=127.0.0.1 GZ_PARTITION="h743-passive-$(cat /proc/sys/kernel/random/uuid)"
exec python3 "$tools/baseline_smoke.py" --baseline "$baseline" --px4 "$px4" \
  --agent-source "$agent_source" --agent "$agent" --output "$output" "$@"
