#!/usr/bin/env bash
set -eo pipefail
repo=/mnt/c/Users/hoang/.codex/worktrees/h743-px4-compatibility/drone_project
for profile in legacy_1_14_passive modern_px4; do (
    source /opt/ros/humble/setup.bash
    old=/home/hoang/drone-px4-compat-20261117/$profile
    if [[ $profile == legacy_1_14_passive ]]; then
        revision=4a0e65f2331b23b9c8352656e9ccb6edeaea5d6c
        export ROS_DOMAIN_ID=87
    else
        revision=97a3c7f01793e2b0b9e5a30425b8e88e69741f27
        export ROS_DOMAIN_ID=88
    fi
    python3 "$repo/deployment/cm5/schema.py" verify "$old" "$old/install" --profile "$profile" --firmware-commit "$revision"
    source "$old/install/local_setup.bash"
    output=/tmp/h743-rollback-20261217/$profile
    mkdir -p "$output"
    cd "$output"
    export CMAKE_BUILD_PARALLEL_LEVEL=2 MAKEFLAGS=-j2 ROS_LOCALHOST_ONLY=1 ROS_LOG_DIR=$output/ros-log
    colcon --log-base log build --merge-install --base-paths "$repo/drone_project/px4_interface_node" \
        --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DPX4_COMPATIBILITY_PROFILE="$profile"
    source install/local_setup.bash
    colcon --log-base log test --merge-install --base-paths "$repo/drone_project/px4_interface_node" --ctest-args --output-on-failure
    colcon test-result --verbose
) done
