# CM5 software-only audit and power-loss recovery

## Environment and recovery

The audit ran on the CM5 in the Ubuntu 22.04.5 ARM64 `drone-ros2` LXD
container using ROS 2 Humble, kernel `6.8.0-1068-raspi`, and four visible CPUs. The working baseline is
`origin/main` at `c6e4a23390e0d5a7d28b1e8277eedd54827b895e`. The preceding
runtime code commit is `2d563045a136a0433f8ad4944f221905f001fabb`. The main
checkout, its pre-existing untracked notes, and the other existing worktree
were preserved.

| Fetched branch | Tip | Use in this audit |
| --- | --- | --- |
| `main` | `c6e4a23` | Baseline for the feature branch |
| `codex/software-audit-integration` | `f245440` | Reviewed vision, rollback, and retained-evidence changes |
| `audit/nxtpx4v2-build-verification` | `ee26988` | Software migration comparison |
| `audit/phase2d-vision-validation` | `d249eaf` | Vision and historical timing evidence |
| `codex/phase8-5-safety-remediation` | `cf4191f` | Earlier release gates and regression history |

Before the unexpected power loss, all five refs had been fetched, the
isolated feature worktree had been created, both schema profiles had staged,
and the offline simulation, deployment and vision checks had executed.
The adjacent-stamp vision regression had passed. Both ROS builds and
vision dependency preparation were in progress. The audit branch had no
commits, and the audit report had yet to be written.

The temporary audit worktree, evidence and build caches were absent after
the reboot. The project checkout and original Git refs were present. Git
object checks on the recovered audit repository reported no object errors.
The audit edits were reconstructed from the session transcript in a
durable isolated worktree under `build/cm5-audit/checkout`, on the same
`codex/cm5-software-only-audit` branch name and base commit. Lost or partial
test logs were replaced by fresh executions where needed for verifiable
evidence. Existing tracked QA evidence was preserved. The interruption
exposed scratch-storage loss. Persistent repository or deployment
corruption was unobserved in this audit.

### Software isolation

Test processes used private DDS domains with Fast DDS UDP limited to
`127.0.0.1`, built-in transports disabled, and ROS localhost-only in the
process environment. Preflight samples on domains 91, 92, 96, and 97 saw only
the probe and its standard ROS endpoints. ROS launch fixtures used synthetic
or remapped inputs and mock command services. The onboard interlock test ran
with `read_only=true`, `sitl_commands=false`, and `monitor_only=true`. Its
rejected service calls generated zero command endpoint publishers. Vision
inputs came from synthetic publishers or image fixtures. Deployment changes
were exercised using temporary directories and fake service commands.
Dependencies were unpacked into an audit-only prefix. No host configuration
or deployed release was changed.

The staged vision stack used apriltag_ros 3.4.0, apriltag_msgs 2.0.2,
cv_bridge 3.2.1, OpenCV 4.5.4, and FFmpeg 4.4.2. The installed archive
packages were extracted into `build/cm5-audit/deps` and used through
process-local prefix and loader variables. The two build profiles used
different build and install prefixes. `schema.py prepare` and `schema.py
verify` checked the exact Git objects and resulting schemas. The profile
test runs used `colcon test --ctest-args --output-on-failure` followed by
`colcon test-result --verbose`. The vision run enabled
`PHASE8_TEST_ROS=1` only in the isolated vision test environment.

## Changes and results

| Check | Results or evidence |
| --- | --- |
| Legacy Humble build | Four packages built successfully. Reused only a filtered, read-only copy of an existing `px4_msgs` install verified against all 184 legacy schemas. |
| Legacy ROS 2 regression | `colcon test-result` reported 103 cases, zero errors, failures, or skips. The separate disconnected onboard launch and interlock test passed. |
| Modern Humble build | Five packages built in 18 min 2 s. Fresh `px4_msgs` and the compiled profile verified against all 272 pinned message and service schemas. |
| Modern ROS 2 regression | `colcon test-result` reported 155 cases, zero errors, failures, or skips. The first separate passive-launch run logged one mission-node SIGSEGV on shutdown despite a successful parent exit. |
| Offline deployment and schema | 40 passed, two skipped in the 42-test run. Both legacy and modern schema contracts verified. The passive ROS case ran separately. The real systemd user-manager unit test remained skipped. |
| Vision on feature branch | Final `colcon test-result` reported 18 passes and zero failures or skips. This covers exact timestamps, synthetic detections, calibration, measurement-time transforms, disconnected input, SQLite recording/playback, encoder failure, interrupted sessions, late topic discovery and empty/corrupt bags. Two focused recording reruns passed. |
| Tracker candidate | Seven tracker unit tests and two ROS tests passed in a detached `f245440` checkout. Candidate results describe that revision. |
| Simulation checks | 36 passed and one skipped. The skip was the generated allocation case. Six additional retained-evidence tests passed. |
| Invalid startup parameters | Five isolated checks passed. The adapter's profile mismatch was also exercised in its launch suite. |
| Static and dependency review | Python compilation, shell parsing, workflow YAML, and whitespace checks passed. Declared geometry messages and pytest as vision test dependencies, and registered pytest with colcon so its default invocation discovers the vision suite. |

- **Safety reception.** The monitor previously renewed a lease based on
  callback receipt and could keep a replayed snapshot fresh. It now requires
  one matched source and an advancing, well-formed adapter system-time
  stamp within the configured timeout. It projects that age onto steady time
  before a snapshot can update safety state or clear the airborne latch.
  The modern integration fixture repeats a healthy snapshot until it
  expires, injects duplicate, reordered and future healthy ground snapshots,
  then verifies recovery with fresh evidence and publisher removal. A staged
  before-and-after replay used an older binary whose safety source and both
  message definitions matched main. At 1.2 seconds of repeating one stamp,
  launch permission remained true on the baseline and expired on the patch.
- **Vision timestamp identity.** Camera frame identity and age now use
  integer nanoseconds. Adjacent epoch stamps remain distinct, and
  noncanonical stamps cannot alias a calibrated image. Camera age and
  disconnect parameters require positive finite values. The opt-in tracker
  remains in the detached candidate checkout.
- **Recording reliability.** A fixed two-second discovery snapshot could
  miss a configured topic on the loaded CM5. The recorder now waits up to
  five seconds, starts promptly when all configured topics appear, and
  preserves a partial list. Empty or malformed bag metadata causes a
  nonzero session result. The integration fixture waits for the bag
  subscriber and source frames before stopping the session.
- **Deployment fixtures.** Added legacy rollback tests for stale passive
  verification and a first activation that fails before verification.
  Fixtures assert the exit status, journal, recovery pointer, and whether a
  previously inactive stack stays stopped. The additional fixtures inject
  a denied selection update, repeat a harmless crashed child three times,
  and corrupt a test journal during startup to assert child termination. Existing fixtures test missing
  artifacts, corrupt state, interrupted transactions, lock release and
  dependency ordering. Actual service lifecycle and prolonged crash-loop
  behavior still require a dedicated disposable systemd sandbox.
- **Retained evidence and CI.** The offline ACK analyzer now ties checks to
  an adapter trace line and digest. Clock replay refuses to overwrite
  existing evidence. The reviewed workflow change adds replay checks and
  keeps logs from each offline suite as artifacts even when a suite fails.
  GitHub rejected the workflow edit because the configured OAuth token
  lacks the `workflow` scope. The full local audit commit is
  `c2a79ea815fa21da6191e1b5d44901f683066f95`. The published branch
  includes the validated software and an inert [workflow patch](phase85-software-checks.patch).
  That patch passed `git apply --unidiff-zero --check`. Hosted workflow
  behavior is pending a workflow-authorized commit.

### Onboard shutdown finding

The initial modern passive launch completed its interlock assertions but
logged `state_machine_manager` exiting with `-11` during the intentional
conflicting-publisher shutdown. The baseline test checked only the launch
process exit code, so it reported a pass. The strengthened test now
requires clean exit reports from the adapter, safety monitor, and mission
manager. The original log is retained as an observed runtime failure.
Five trace-instrumented modern repetitions and eight regular modern
repetitions passed with clean exits. Both regular legacy repetitions also
passed. No backtrace established a production root cause.

The audit disposition is **374 passed, 1 failed, and 3 skipped**. This
includes 103 legacy and 155 modern colcon cases, 18 vision cases, 40
deployment cases, 36 offline simulation cases, six retained-evidence
cases, one legacy passive launch, nine detached candidate cases, five
invalid-startup checks, and one before-and-after safety replay. The
observed modern passive shutdown failure is counted once. Diagnostic
repeats, earlier fixed failures, and build retries are excluded from the
totals. The skips were the optional passive ROS case in the offline
deployment invocation, the real systemd user-manager case, and the
generated allocation case. The passive ROS fixture ran separately.

### Mission transition matrix

The table covers the mission core when its corresponding mode is explicitly
enabled in fixtures. The legacy onboard profile stays in `STANDBY` and
rejects operator start, abort, and reset requests in monitoring-only mode.

| State | Forward transition or steady condition | Rejection, timeout, or recovery coverage |
| --- | --- | --- |
| `STANDBY` | Starts here on initialization and restart. Authorized start leads to `PREFLIGHT`. | Missing, stale, inconsistent or blocked prerequisites deny start. Passive launch denies controls and advertises no flight-command publisher. |
| `PREFLIGHT` | Verified external arming while landed and matching safety phase leads to `ARMED_WAITING`. | Safety handoff is bounded; stale data, fault or deadline ends progress. ACK alone is insufficient. |
| `ARMED_WAITING` | Verified throw event with airborne telemetry leads to `THROW_LAUNCH`. | Landed feedback cannot advance. Loss of native observation, delay, uncertain response and timeout exercise recovery paths. |
| `THROW_LAUNCH` | Verified external launch completion leads to `STABILIZE`. | Late, unverified, duplicate or out-of-order events cannot advance. |
| `STABILIZE` | In the opt-in native path, returns to `STANDBY` with success after verified stabilization in hold. The staged fixture advances to `SEARCH_TAG`. | Expired, future, reordered or unqualified observations prevent completion. |
| `SEARCH_TAG` | Verified acquisition leads to `TRACK_TAG`. | Missing or invalid observations, stage timeout and overall deadline stop progress. |
| `TRACK_TAG` | Fresh heartbeats retain tracking. Loss or expiry returns to `SEARCH_TAG`. A verified landing-ready observation requires visual permission and active precision-land mode to advance. | Replayed events cannot refresh tracking. Existing safety policy denies visual landing. |
| `PRECISION_LAND` | Fresh, disarmed, landed evidence yields successful `STANDBY` in the opt-in core fixture. | Timeout, missing permission or inconsistent data stop normal progress. |
| `RECOVERY` | Requires fresh safe-ground confirmation for `ABORTED`. | Operator abort records intent; stage events cannot complete recovery. Timeout yields `FAULT`. |
| `ABORTED` | Reset to `STANDBY` requires verified safe disarmed ground. | Invalid reset and uncertain command outcomes remain blocked. |
| `FAULT` | Explicit reset to `STANDBY` requires fresh, verified safe disarmed ground. | Repeated fault/stale input cannot make the mission ready. |

### SITL findings and release gates

Replaying the retained adapter trace reproduced 44 dispatch rows, 11 ignored
ACK rows, and an ACK source stamp 80 ms before request 80's dispatch fence.
Retained replay reproduced the signed recovery ACK deltas and kept readiness
incompletion, armed terminal FAULT, and unconfirmed terminal transitions as
failures. The separate command 401 window still lacks adapter dispatch rows
needed for causal attribution. ROS-only fixtures covered readiness rejection,
lost/delayed replies, bounded retries and unconfirmed recovery with mock
services. These checks leave the clock-domain mapping and full recovery
acceptance gates open. Gazebo and the qualified simulator build were
unavailable on this container, and a separate network namespace could not
be created. Fresh SITL reproduction needs the provisioned isolated host.

### AprilTag and recording

The detached candidate replayed the three external fixtures at
`b7c0ebe9aa20f82ec7a828579004f9e706bfecd9`. It matched 9/12, 13/25, and 7/10
annotated detections respectively, or 29/47 aggregate with zero unexpected
detections. The fixtures use one tag identity and surrogate intrinsics.
Synthetic tests covered IDs 0 and 1 and blank frames. The tracker candidate
verified exact acquisition-time joining, duplicate and reordered input,
target loss, expiry, and reacquisition. Calibrated pose accuracy and
flight integration remain unverified.

The first resumed vision run exposed a missing shared-library path in the
extracted detector prefix and a recorder discovery timeout. The detector
passed after the prefix was corrected. Once registered with colcon, the
recording test reproduced the discovery failure. After the bounded discovery
change, it exposed a second defect: an empty bag could be reported as
successful if recording stopped before rosbag matched the source. Both
failed runs and their XML were saved before rerunning. A separate candidate
command replaced the Python import path and produced two import errors.
The corrected candidate execution passed both ROS tests.

### Resource measurements

Three complete safety monitor and monitor-only mission-manager process
cycles used 50 Hz synthetic state and four seconds of steady measurement
per cycle. Three additional adapter cycles used a 50 Hz synthetic status
stream and the same measurement window. Startup was measured from spawn to the first fresh expected
output. Shutdown used SIGINT and process reap. GNU time measured node
lifetime CPU as a fraction of one core and peak RSS. Background audit
compilation was active.

| Metric | Passive adapter | Safety monitor | Mission manager |
| --- | ---: | ---: | ---: |
| Startup, median and range | 150 ms, 147–162 ms | 527 ms, 192–1,782 ms | 1,157 ms, 262–2,959 ms |
| Shutdown, range | 114–164 ms | 165–172 ms | 164–169 ms |
| Node lifetime CPU, range | 2.33–2.35% | 2.25–3.27% | 2.75–4.37% |
| Peak RSS, range | 23.25–23.38 MiB | 20.63–21.00 MiB | 21.75–22.00 MiB |
| Output rate, range | 9.95–9.99 Hz | 9.96–9.99 Hz | 9.96–9.99 Hz |

A two-process DDS echo delivered 800/800 messages at 500.2 sends/s,
with 2.33 ms median, 21.82 ms p95, and 45.42 ms maximum round-trip latency.
This short sample verifies repeated creation, discovery and cleanup.
A long-running memory slope and dedicated load envelope remain open.
The first measurement attempt could not read child `/proc` entries in
the sandbox. A second attempt included queued pre-restart messages and
was superseded by the run with a per-spawn timestamp fence.

### Raw evidence

Evidence is retained beneath the original workspace's ignored
`build/cm5-audit/` directory. The main evidence files are
`evidence/legacy-build.log`, `evidence/legacy-test-result.log`,
`evidence/legacy-passive-ros.log`, `evidence/modern-build.log`,
`evidence/modern-test-result.log`, `evidence/deployment-final.log`,
`evidence/simulation-resumed.log`, `evidence/retained-sitl.log`,
`evidence/safety-replay-before-after.log`,
`evidence/vision-colcon-verified-result.log`, and the retained
`evidence/vision-colcon-before-discovery-fix.log` and
`evidence/vision-colcon-empty-bag.log` failure traces. Candidate results and
resource measurements are in
`evidence/candidate-vision-ros-rerun.log`,
`evidence/performance-confirmed.json`, and
`evidence/adapter-performance.json`. The original shutdown observation is
in `evidence/modern-passive-ros.log`, with trace attempts in
`evidence/modern-shutdown-diagnostic-*.log` and checked regular reruns in
`evidence/*-passive-audited-*.log`. The measurement script is
`evidence/measure_passive.py`. Build and test XML are under each profile's
`build/` test-results tree. Candidate and failed attempts retain their
separate logs. Relevant tracked historical evidence lives in
[Phase 2C test results](phase2c/TEST_RESULTS.md) and
[Phase 8.5 release gates](phase8_5/RELEASE_GATES.md).

### Remaining software milestones

| Priority | Remaining requirement |
| --- | --- |
| P0 | Run clock-qualified adverse and nominal SITL on the dedicated disconnected host. Bound native-to-Agent clock mapping with independent dispatch and ACK identity, and obtain terminal disarmed recovery evidence within the measured recovery envelope. |
| P1 | Reproduce the observed modern mission-node shutdown SIGSEGV with a symbolized stack trace. Keep child exit assertions in the passive suite. |
| P1 | Exercise release permissions, service crashes and restart limits in a disposable systemd sandbox. Add long-running memory, DDS loss and load tests on a quiet ARM64 runner. |
| P1 | Validate calibrated pose and timing error. Review the standalone tracker and the passive mission handoff before considering any visual-landing functionality. |
| P2 | Add a provisioned ARM64 Humble CI lane for the legacy-only build, localhost ROS tests and recorded evidence artifacts. Keep clock-qualified x86-64 SITL separate. |
