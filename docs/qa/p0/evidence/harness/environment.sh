#!/bin/bash
set -eo pipefail
cd /mnt/c/dev/drone_project
{
  date --utc --iso-8601=seconds
  uname -a
  cat /etc/os-release
  python3 --version
  git -C /home/hoang/PX4-Autopilot rev-parse HEAD
  git -C /home/hoang/Micro-XRCE-DDS-Agent describe --tags --always
  grep -E 'CMAKE_PROJECT_VERSION:|CMAKE_HOME_DIRECTORY:' /var/tmp/drone-phase7-agent-final/build/CMakeCache.txt
  sha256sum /home/hoang/PX4-Autopilot/build/px4_sitl_default/bin/px4 /var/tmp/drone-phase7-agent-final/build/MicroXRCEAgent
  /var/tmp/drone-phase2a-w1w4qy6u/lab-venv/bin/python -c 'import importlib.metadata as m; print({name:m.version(name) for name in ("pymavlink", "lxml", "fastcrc")})'
  systemctl is-active systemd-timesyncd
  cat /sys/module/hv_utils/parameters/timesync_implicit
} > docs/qa/p0/evidence/environment.txt 2>&1
export PX4_ROOT=/home/hoang/PX4-Autopilot PYTHONNOUSERSITE=1
/var/tmp/drone-phase2a-w1w4qy6u/lab-venv/bin/python -m unittest discover -s drone_project/simulation/test -v > docs/qa/p0/evidence/offline-simulation-pinned.txt 2>&1
PX4_LEGACY_SOURCE=/mnt/c/dev/drone_project/.phase6/compat-validation/vendor-firmware PX4_MODERN_SOURCE=/home/hoang/PX4-Autopilot PX4_MODERN_COMMIT=97a3c7f01793e2b0b9e5a30425b8e88e69741f27 python3 -m unittest discover -s deployment/cm5/tests -v > docs/qa/p0/evidence/deployment-both-schemas.txt 2>&1
