#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/humble/setup.bash
source /var/tmp/drone-phase2a-w1w4qy6u/install/local_setup.bash
export PATH=/var/tmp/drone-phase2a-w1w4qy6u/lab-venv/bin:$PATH
export PYTHONNOUSERSITE=1 ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=73 GZ_PARTITION=phase2b-preflight
export MICRO_XRCE_AGENT=/var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent
exec python3 docs/qa/phase2b/probe_preflight.py \
  --stack /var/tmp/drone-phase2a-w1w4qy6u/source/drone_project/simulation/tools/run_stack.py \
  --output /mnt/c/dev/drone_project/docs/qa/phase2b/evidence/native-probe
