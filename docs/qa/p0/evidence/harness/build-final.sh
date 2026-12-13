#!/bin/bash
set -eo pipefail
cd /mnt/c/dev/drone_project
for P0_PROFILE in modern_px4 legacy_1_14_passive; do (
  source /opt/ros/humble/setup.bash
  P0_WS=/home/hoang/drone-px4-compat-20261117/$P0_PROFILE
  source "$P0_WS/install/local_setup.bash"
  python3 deployment/cm5/schema.py verify "$P0_WS" "$P0_WS/install" --profile "$P0_PROFILE" > "docs/qa/p0/evidence/schema-$P0_PROFILE-final.txt" 2>&1
  cd "$P0_WS"
  colcon build --merge-install --base-paths /mnt/c/dev/drone_project/drone_project/px4_interface_node /mnt/c/dev/drone_project/drone_project/safety_monitor /mnt/c/dev/drone_project/drone_project/state_machine_manager --packages-select px4_interface_node safety_monitor state_machine_manager --cmake-args -DPX4_COMPATIBILITY_PROFILE="$P0_PROFILE" > "/mnt/c/dev/drone_project/docs/qa/p0/evidence/build-$P0_PROFILE-final.txt" 2>&1
) done
