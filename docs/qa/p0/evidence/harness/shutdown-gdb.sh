#!/bin/bash
set -eo pipefail
source /opt/ros/humble/setup.bash
source /home/hoang/drone-px4-compat-20261117/legacy_1_14_passive/install/local_setup.bash
export PX4_COMPATIBILITY_PROFILE=legacy_1_14_passive ROS_LOCALHOST_ONLY=1 CM5_TEST_ROS=1
export PYTHONNOUSERSITE=1 ROS_LOG_DIR=/mnt/c/dev/drone_project/.phase6/p0/gdb-ros-logs
unshare --user --map-root-user --net bash -c 'ip link set lo up multicast on; python3 /mnt/c/dev/drone_project/.phase6/p0/shutdown-gdb.py' > /mnt/c/dev/drone_project/docs/qa/p0/evidence/passive-legacy-shutdown-gdb.txt 2>&1
