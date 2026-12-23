#!/usr/bin/env bash
# Offline source/schema/ROS checks only. No PX4 process or deployment service.
set -eo pipefail
[[ $# == 3 || $# == 4 ]] || { echo 'Usage: validate_h743.sh NEW_OUTPUT_ROOT PX4_SOURCE PX4_MSGS_SOURCE [STABLE_PASSIVE_PROFILE]' >&2; exit 1; }
repo=$(cd "$(dirname "$0")/../../.." && pwd)
. "$repo/deployment/cm5/lib.sh"
output=$(realpath -m "$1")
[[ ! -e $output ]] || die 'Output must be new; retain failed evidence.'
mkdir -p "$output"
source_ros
profile=${4-h743_v2_px4_1_18_passive}
case $profile in h743_v2_px4_1_18_passive|nxt_dual_px4_1_18_passive) ;;
    *) die 'Select an audited stable passive profile.' ;;
esac
revision=935addf1d6bec6e955b155494a52e7eb4b750eb3
python3 "$repo/deployment/cm5/schema.py" check-messages "$3" \
    df266a085bee25557883dd387efcaee2d837f39c --profile "$profile"
python3 "$repo/deployment/cm5/schema.py" prepare "$output" "$2" "$revision" --profile "$profile"
export CMAKE_BUILD_PARALLEL_LEVEL=${VALIDATION_JOBS:-2} MAKEFLAGS=-j${VALIDATION_JOBS:-2}
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=89 ROS_LOG_DIR=$output/ros-log
export PX4_COMPATIBILITY_PROFILE=$profile
cd "$output"
packages=("$output/px4_msgs" "$repo/drone_project/px4_interface_node"
          "$repo/drone_project/safety_monitor" "$repo/drone_project/state_machine_manager")
colcon --log-base log build --base-paths "${packages[@]}" --merge-install --executor sequential \
    --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DPX4_COMPATIBILITY_PROFILE="$profile"
python3 "$repo/deployment/cm5/schema.py" verify "$output" "$output/install" \
    --profile "$profile" --firmware-commit "$revision"
set +u
source "$output/install/local_setup.bash"
colcon --log-base log test --merge-install --base-paths "${packages[@]}" \
    --packages-select px4_interface_node safety_monitor state_machine_manager --executor sequential \
    --ctest-args -R 'test_h743_telemetry|test_safety_policy|test_mission_machine|test_mission_node' --output-on-failure
colcon test-result --verbose
CM5_TEST_ROS=1 python3 -m unittest discover -s "$repo/deployment/cm5/tests" -p test_passive_ros.py -v
