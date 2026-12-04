#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/humble/setup.bash
source /var/tmp/drone-phase2a-w1w4qy6u/install/local_setup.bash
export PYTHONNOUSERSITE=1 ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=74
output=${1:?Supply a new evidence directory}
test ! -e "$output"
mkdir -p "$output"
exec launch_test drone_project/state_machine_manager/test/test_throw_node.py \
  --junit-xml "$output/handoff.xml"
