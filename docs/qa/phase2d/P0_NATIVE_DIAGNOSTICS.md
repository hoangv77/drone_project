# P0E native, non-actuating diagnostics

This complements [the full SITL runbook](NATIVE_LINUX_SITL.md); its powered
campaign command is **not** part of P0E. Do not launch run_lab_validation.py,
run_stack.py or a throw world for this diagnostic qualification.

## Access and prerequisites

Obtain an approved host alias, unprivileged account and dedicated Ubuntu 22.04
bare-metal allocation, permission for a loopback-only user/network namespace,
and independently reviewed absence of attached flight hardware and device
passthrough. A hosted generic CI machine, WSL or LinuxKit result cannot supply
that provenance. The checker conservatively refuses virtualized/containerized
hosts; for a container on native Linux retain independent host evidence and
qualify the bare-metal namespace first. Do not bypass its refusal as a pass.

Reuse Humble, Gazebo Harmonic, matching modern_px4 schemas, the exact pinned
PX4 build, Agent **v2.4.2** and pinned replay venv. Never take a binary hash
from a different architecture. Obtain reviewed binary hashes from provisioned
build provenance; copying current hashes into expected values is not provenance.
The read-only checker inspects metadata/hashes and never executes PX4/Agent.
It does not certify that every possible physical connection is absent.

Inside a newly isolated namespace (no devices, host network or Docker socket):

```bash
unshare --user --map-root-user --net bash
ip link set lo up multicast on
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=76 GZ_IP=127.0.0.1 PYTHONNOUSERSITE=1
python3 drone_project/simulation/tools/check_native_prerequisites.py \
  --px4-root /inputs/PX4-Autopilot \
  --agent /inputs/agent/build/MicroXRCEAgent \
  --agent-cmake-cache /inputs/agent/build/CMakeCache.txt \
  --expected-agent-sha256 "$REVIEWED_AGENT_SHA256" \
  --expected-px4-sha256 "$REVIEWED_PX4_SHA256" \
  --replay-python /inputs/replay-venv/bin/python \
  --output /evidence/new-run/prerequisites.json
python3 drone_project/simulation/tools/probe_clock.py --seconds 60 \
  --output /evidence/new-run/idle-clock.json
```

Exit 2 means prerequisites failed; preserve the JSON. Outputs are new paths,
never overwrite failed evidence. Record source HEAD, binary/schema hashes,
virtualization detection, kernel, CPU affinity, clock authority, process list
and isolation configuration. The checker does not measure clock stability.
Run the existing continuous probe across the entire diagnostic workload and
verify its last monotonic sample covers completion with qualified_workload_clock.
Retain unchanged 50 ms maximum step, 50 ms cumulative change and 200 ms gap.

## Event-time experiment after prerequisites pass

Use the existing reviewed disarmed preflight-only fixture
[native_ack_echo_probe.py](native_ack_echo_probe.py), on a separately reviewed
non-actuating SITL launcher with actuator outputs unavailable. The repository's
powered campaign launcher must not be substituted. Native runner access and
such a launcher are prerequisites still missing in this session.

After that separately reviewed launcher has established a disarmed, actuator-free
instance in the same namespace, use the existing diagnostic tools:

```bash
python3 deployment/cm5/schema.py verify /inputs/workspace /inputs/workspace/install \
  --profile modern_px4 --firmware-commit 97a3c7f01793e2b0b9e5a30425b8e88e69741f27
python3 drone_project/simulation/tools/measure_native_clock.py \
  --px4-bin /inputs/PX4-Autopilot/build/px4_sitl_default/bin \
  --instance 0 --samples 60 --output /evidence/new-run/listener-clock.jsonl
python3 docs/qa/phase2d/native_ack_echo_probe.py \
  --output /evidence/new-run/preflight-echo.json
```

Retain every listener row/error and raw output; the observer's exit zero means
at least one observation, not a complete valid window. The echo's one-allocation
marker requires a new disposable namespace/session environment for each attempt.
Its callback records the writer found by discovery, rather than the actual
callback GID; route discovery does not prove sample identity through replacement.
The operational C++ adapter's callback-source checks are stronger and unchanged.

Record independent native command/ACK generation stamps, serializer input cap,
XRCE offset at each serialization/deserialization boundary, Agent realtime and
monotonic brackets, Gazebo clock samples, DDS writer/reader GIDs and ROS receipt
wall/monotonic times. A listener query only bounds its own HRT read. Its interval
cannot be extrapolated to ACK generation without an independently validated
rate/offset envelope; callback receipt is not event time. ULog acquisition and
source provenance must bind native events to the same diagnostic session.

Measure startup/convergence, steady progression, deliberate simulation slowdown,
pause/resume and session/writer replacement separately. Reject malformed,
non-advancing, discontinuous and uncovered intervals; retain failures. No new
ARM, LAND, OFFBOARD or retries of uncertain commands are allowed. The existing
echo sends only two RUN_PREARM_CHECKS requests and is diagnostic, not authority.

## ACK evidence and stopping conditions

The offline correlate helper tests a *claimed*, independently witnessed token
and generation interval; it does not produce either. A unique correlation is
not a terminal ACCEPTED result or independently fresh confirming state. Retain
both source-newer status and contrary evidence across the full bounded window.
Stop on route replacement, missing/duplicate ACKs, clock failure, contradictory
state or any armed sample. Do not restart through an uncertain transaction.

There are only 63 echo slots with 255 sequences each. Distinct UUIDs separated
by 63 alias the first address. A local UUID or request ID is not on-wire session
identity. Require a reviewed non-reuse/session-isolation contract, stable native
consumer/ACK/status writers and independently bounded event time before any
operational correlation proposal. These diagnostics cannot qualify P0A/P0B or
flight on their own. Keep operational adapter fences and all release gates.
