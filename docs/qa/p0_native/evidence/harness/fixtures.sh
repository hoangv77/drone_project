#!/bin/bash
set -o pipefail
repo=$(cd "$(dirname "$0")/../../../../.." && pwd)
cd "$repo"
out="$repo/docs/qa/p0_native/evidence"
ip link set lo up multicast on
result=0
for profile in modern_px4 legacy_1_14_passive; do (
  source /opt/ros/humble/setup.bash
  workspace=/home/hoang/drone-px4-compat-20261117/$profile
  python3 deployment/cm5/schema.py verify "$workspace" "$workspace/install" --profile "$profile" > "$out/schema-$profile.txt" 2>&1 || exit 1
  source "$workspace/install/local_setup.bash"
  export PYTHONNOUSERSITE=1 ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=78 PX4_COMPATIBILITY_PROFILE="$profile"
  export ROS_LOG_DIR="$repo/.phase6/p0e/ros-$profile"
  mkdir -p "$ROS_LOG_DIR"
  if [[ $profile == modern_px4 ]]; then test_file=test_flight_mode.py; else test_file=test_legacy_telemetry.py; fi
  python3 -m launch_testing.launch_test "$repo/drone_project/px4_interface_node/test/$test_file"     --junit-xml "$out/adapter-$profile.xml" > "$out/adapter-$profile.txt" 2>&1
) || result=1
done
exit "$result"
