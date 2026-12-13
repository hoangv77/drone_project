#!/bin/bash
set -o pipefail
cd /mnt/c/dev/drone_project
ip link set lo up multicast on
P0_RESULT=0
for P0_PROFILE in modern_px4 legacy_1_14_passive; do (
  source /opt/ros/humble/setup.bash
  P0_WS=/home/hoang/drone-px4-compat-20261117/$P0_PROFILE
  source "$P0_WS/install/local_setup.bash"
  export PYTHONNOUSERSITE=1 ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=71
  export PX4_COMPATIBILITY_PROFILE="$P0_PROFILE"
  export ROS_LOG_DIR=/mnt/c/dev/drone_project/.phase6/p0/ros-logs-wrapped
  P0_STATUS=0
  for P0_PACKAGE in px4_interface_node safety_monitor state_machine_manager; do
    ctest --test-dir "$P0_WS/build/$P0_PACKAGE" --output-on-failure > "docs/qa/p0/evidence/ros-$P0_PROFILE-$P0_PACKAGE-final.txt" 2>&1 || P0_STATUS=1
  done
  CM5_TEST_ROS=1 python3 -m unittest discover -s deployment/cm5/tests -p test_passive_ros.py -v > "docs/qa/p0/evidence/passive-$P0_PROFILE-final.txt" 2>&1 || P0_STATUS=1
  exit "$P0_STATUS"
) || P0_RESULT=1
done
exit "$P0_RESULT"
