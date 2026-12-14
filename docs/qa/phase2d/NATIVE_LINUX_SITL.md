# Native Linux qualification runner

For the non-actuating P0E scope, use [P0 native diagnostics](P0_NATIVE_DIAGNOSTICS.md).
The full campaign below includes powered scenarios and is outside that scope.

Use a dedicated Ubuntu 22.04 Linux runner with no flight hardware, ROS 2
Humble, Gazebo Harmonic, the checkout's pinned PX4 SITL build, Micro
XRCE-DDS Agent v2.4.2 and an offline wheelhouse. Record the native kernel,
CPU allocation, image digest if containerized, architecture, binary
hashes and the source revision. PX4 and Agent hashes are
architecture-specific. Keep the clock authority stable throughout the run.

The existing trusted extended workflow uses an isolated network namespace
on Linux. A disposable container is also suitable on a native Linux host
if it exposes only loopback and has no Docker socket, host network,
device mappings or published ports. Give it a read-only checkout and
pinned inputs, plus an empty writable evidence directory. Copy tracked
source into a writable Linux checkout before invoking the lab. Do not
run other builds or simulator jobs on the same CPU allocation.

Run inside the isolated environment:

```bash
export ROS_LOCALHOST_ONLY=1 GZ_IP=127.0.0.1 PYTHONNOUSERSITE=1
export PIP_NO_INDEX=1 PIP_FIND_LINKS=/inputs/wheels
sha256sum /inputs/agent/bin/MicroXRCEAgent /inputs/firmware-modern/build/px4_sitl_default/bin/px4
python3 drone_project/simulation/tools/run_lab_validation.py \
  --monitor-cpu 7 --build-jobs 3 \
  --px4 /inputs/firmware-modern --agent /inputs/agent/bin/MicroXRCEAgent \
  --output /evidence/native-linux-run
```

Set `--monitor-cpu` to a CPU in the process affinity mask and leave at
least one other CPU for the workload. Omit the option for a diagnostic
shared-CPU baseline. Avoid a narrow shared CFS quota that can throttle
the probe and workload together even when CPU affinity is disjoint.
Affinity reserves a CPU from the launched workload. The kernel and
other jobs can still schedule on it.

The lab verifies schemas, rebuilds the affected packages, executes focused
assertions, and runs the nominal and four adverse scenarios. The 60-second
idle check and full workload check retain 50 ms step, 50 ms cumulative
offset and 200 ms sampling-gap limits. Qualification still requires
fresh terminal evidence and the other release gates. Preserve validation
JSON, phase intervals, clock samples, cgroup counters, per-trial metrics,
signed child exit statuses, ULogs, ROS XML and failure logs.

On macOS retain the process-lifetime `caffeinate -i` assertion and host
sleep log. A macOS result cannot characterize native Linux scheduling.
A native Linux measurement is independently scoped to its tested
runner, version and workload.
