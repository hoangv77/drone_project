# P0E native clock and ACK evidence qualification

December 13, 2026. **P0A and P0B remain incomplete. All physical flight and
autonomous release gates remain closed.** Native qualification is blocked by
infrastructure, not an implementation failure.

Baseline: `53a88c768e98b988918c2118d2a5ff24f12df4f2`.
Final implementation/test candidate: `991b7de0a39ee671b34e088e010bb3bd2f687c10`.
Evidence delivery: `ce992db6c2bff413bf154555ea0e51f75c1ed6b0`.
Branch: `codex/p0-native-clock-ack-validation`. This closing documentation update
changes no tested implementation; its own revision is available in Git history.
No development branches merged.

## Prior proposals and baseline

Fetched origin before branching; the published P0 baseline still equals the
previously reviewed commit above. Initial checkout was clean. Read the P0
report/checkpoint, development remediation/preflight reports, Phase 2C clock
analysis, native Linux runbook, December 10 follow-up and release gates.

| Proposal | Fetched tip | Incorporation |
|---|---|---|
| codex/development-sitl-clock-ack | 09b8a60 | Ancestor: pointwise native observer, isolated probes and offline proof already present |
| codex/development-sitl-safety-qualification | ba71a7d | Ancestor: readiness, replay and supervisor guards already present |
| codex/development-preflight-sitl | a75b2ce | Ancestor: adapter lifecycle observations already present |
| codex/development-stack-remediation | 2fed67a | Ancestor: finite return-address echo, route/readiness and terminal evidence checks already present |
| audit/phase2d-vision-validation | d249eaf | Not an ancestor; compared relevant diagnostics. Baseline contains later malformed-log checks, lifecycle parsing, native echo and clock replay; no duplicate implementation imported |

Exact proposal hashes and unchanged boundary diffs are in
[provenance.json](p0_native/evidence/provenance.json). Historical observations
retain their original scope and verdicts. The earlier native echo distinguished
two addresses but failed both timestamp fences; it is not an operational protocol.

## Environment and isolation

User confirmed no known native Ubuntu runner or approved SSH access. Available:
Windows/WSL2 Ubuntu 22.04, Mac/Docker Desktop and a non-runnable project Cloud
environment. The generic runnable Cloud defaults have no qualified runner
provenance. The self-hosted workflow label is a scheduling requirement, not proof
of machine availability. Infrastructure search stopped after this confirmation.

Local kernel: `6.18.58.1-microsoft-standard-WSL2`. Reused cached Humble, modern
and legacy overlays, exact pinned PX4 checkout, pinned replay venv and the separate
Agent v2.4.2 binary; the default Agent source remains v2.4.3. No installations or
PX4/ROS rebuilds. The checker verifies matching binary hashes and v2.4.2 CMake
provenance without launching PX4 or Agent.

Worktree: `C:/Users/hoang/.codex/worktrees/p0-native-clock-ack/drone_project`.
Another chat switched the shared checkout before the initial documentation commit;
only that own commit was cherry-picked into this separate worktree. Lifecycle
files/branch history were preserved. Scratch, ROS logs and XML use this worktree's
`.phase6/p0e/` and `docs/qa/p0_native/evidence/`; cached build/test outputs were not
written. Agent 1's safety-monitor lifecycle work is outside this branch.

## Hypothesis, corrections and evidence

Hypothesis: malformed observations or duplicates with the same claimed identity
must not establish unique offline proof. Focused pre-correction counterexamples
confirmed the gaps below; deterministic regressions now reject them.

| Before correction | Implemented behavior |
|---|---|
| Float ACK source accepted; string receipt raised TypeError | Require integer clocks/tokens, valid identity/address types and a boolean external flag; malformed records fail closed |
| Malformed/late/old matching duplicate discarded, leaving one accepted candidate | Count claimed same-identity observations before time filtering; ambiguous windows fail closed |
| Duplicate listener samples and negative RTT accepted; numeric prefixes could be parsed from malformed fields | Require one timestamp/field, full integer field syntax, nonnegative RTT and valid integer clock brackets |
| Duplicated state fields, truncated or concatenated command records ignored around confirmed responses | Invalidate malformed/contradictory command observation windows |
| Probe omitted exact initial wall/monotonic anchors | Retain original integer anchors for complete raw replay |

Evidence: [before-correction.txt](p0_native/evidence/before-correction.txt),
[state-before-correction.txt](p0_native/evidence/state-before-correction.txt),
[final deterministic log](p0_native/evidence/offline-simulation-final.txt).
No operational adapter acceptance, timestamp fence or command authority changed.

The read-only [native prerequisite checker](../../drone_project/simulation/tools/check_native_prerequisites.py)
checks native Ubuntu/virtualization, loopback environment, exposed serial/Docker
endpoints, CPU availability, pinned source/binary provenance, Humble/Gazebo
presence and pinned replay packages. It conservatively refuses WSL/containers and
never sets runtime mapping or operational ACK qualification true. A prerequisite
pass still needs independent hardware-free host/isolation review and timing
measurements. Its WSL exit 2 is expected negative coverage.

## Clock-domain review

| Domain | Supported interpretation |
|---|---|
| Windows host wall | Earlier host probe only; not newly executed or a PX4 event-time bound |
| Windows host monotonic | Host duration/reference, without guest/native alignment |
| WSL guest wall | New restoring-wrapper observations below; independent of PX4 virtual progression |
| WSL guest monotonic | Local deadlines, gaps and workload coverage, without cross-host alignment |
| PX4 native | Historical uORB generation/HRT, driven by simulation in pinned SITL |
| Gazebo simulation | Physics/virtual progression; pause/slowdown changes its rate relative to realtime |
| Agent | Collocated realtime is an observer assumption, not a measured XRCE event-time error bound |
| ROS receipt | Callback wall/monotonic observation, never source generation time |

The retained pointwise summary has 75 observations but only 39 distinct native
sample stamps: 36 consecutive repeats. Listener HRT reads advance without native
read regression; no malformed offset intervals were found. Widths remain
5.585-22.521 ms. Cached repeats are not 75 independent timesync exchanges.
This summarized artifact lacks raw query brackets for independent full interval
reconstruction. It supplies neither an inter-query rate bound nor an
ACK-generation map. See [historical-domain-review.json](p0_native/evidence/historical-domain-review.json).

Historical P0 wrapped clock JSON lacked exact initial integer anchors, preventing
complete raw replay of its first interval from that JSON alone. Original verdicts
are retained. New probe outputs preserve both anchors; exact replay matches all
derived fields. No callback-time substitution or extrapolation was introduced.
The historical native echo's +8.509/+8.000 ms native ACK progression coexists with
translated ACKs future-at-receipt or before-dispatch; neither is reclassified.

## ACK and confirming-state evidence

The offline correlate helper assumes an independently witnessed native token,
complete bounded observation window and validated generation-time interval.
It does not create those facts, encode a terminal result or observe state.
Correlation alone is not command success. The separate evidence checks retain
terminal ACCEPTED plus fresh confirming state; contrary or missing state cannot
be replaced by a matching ACK.

New cases cover corrupted numeric/type evidence, malformed intervals, ambiguous
duplicates in both orders, late/future/stale/missing evidence, repeated commands,
session/writer replacement, exact 50 ms limits and one microsecond beyond,
contradictory state logs and finite diagnostic address reuse. UUIDs 1 and 64
produce the same first echo address: only 63 slots with 255 sequences exist.
A report UUID is not on-wire session identity. The diagnostic callback also uses
discovered writer identity, not actual callback GID; route discovery cannot prove
sample identity through replacement. The operational C++ source checks remain
stronger and unchanged. No operational identity contract was established.

Rejected alternatives: receipt-time substitution, pointwise-interval extrapolation,
permissive timestamp tolerance, deduplicating ambiguity into a pass, assuming
finite addresses globally unique, accepting ACK/mode alone, uncertain-command
retries, or classifying short clock coverage as qualified. Requirements stay intact.

## Executed checks

| Check | New result and scope |
|---|---|
| Cached pinned simulation/offline suite | 78 passed, no skips; repeated after final log-parser correction |
| Exact-byte historical replay | 15 passed, no skips, including two new echo limitation/contradiction checks; failed flight verdicts retained |
| Historical Phase 2B clock replay | Retained ACK deltas -80.662, -79.948, -79.348 ms and mapping lag reproduced; historical, not new live evidence |
| Modern disconnected adapter | 45 XML leaf cases passed; no failures/errors/skips |
| Legacy disconnected passive adapter | 3 XML leaf cases passed; no failures/errors/skips; telemetry-only interlocks retained |
| Cached exact-schema verification | 272 modern / 184 legacy schemas verified against their pins |
| Native prerequisite check on WSL | Exit 2 expected: non-native, non-loopback host namespace and unset isolation environment rejected |
| Syntax/diff | Python compilation, corrected fixture Bash syntax, Git diff whitespace checks passed |
| New raw clock replay | Both final recordings exactly reproduce derived fields from integer anchors |

No fresh ROS/C++ build was needed: adapter/messages/mission/safety/deployment and
firmware schemas are unchanged. Exact-profile cached builds were reused without
writing their outputs. Full ROS package suites, lifecycle checks and ARM64 were
not repeated: unchanged or independently owned behavior gains no new qualification.
Native event-time experiments and powered SITL were not run because prerequisites
remain missing and powered qualification is outside scope.

### Wrapped clock checks

| Window | Duration | Max step | Max cumulative change | Max gap | Disposition |
|---|---:|---:|---:|---:|---|
| Final idle | 60.028 s | 0.045298 ms | 0.049805 ms | 50.851590 ms | Limits passed |
| Adapter workload | 40.533 s | 0.054370 ms | 0.059023 ms | 53.430387 ms | Limits passed for observed window; full workload qualification **false**, below existing 60 s minimum |

The monitor covered fixture completion and stayed alive, but the existing
qualified_workload_clock gate still fails the short duration. The overall
wrapped harness is not a qualification pass. No redundant campaign was run to
manufacture a longer window. Guest timesyncd active and timesync_implicit=Y were
restored. Limits remain 50 ms step/change and 200 ms gap. See
[verification-summary.json](p0_native/evidence/verification-summary.json),
[wrapped-results-final.json](p0_native/evidence/wrapped-results-final.json), raw
clock JSON and adapter XML/logs in [evidence](p0_native/evidence/).

### Retained harness failures

WSL Git rejected this Windows worktree's gitdir path. Windows Git archive then
applied core.autocrlf to JSON, causing the unchanged digest assertion to fail.
A new `git -c core.autocrlf=false archive` export matched exact Git blob bytes
and all 15 checks passed. Original evidence/expected digests were not edited.
The initial wrapped shell's CRLF stopped execution before schema/ROS; its
0.154-second monitor is not workload coverage. A new LF-only script ran both
profiles. Failed artifacts remain separate, including the first replay log.
See [harness-attempts.txt](p0_native/evidence/harness-attempts.txt) and snapshots.

### Hosted fast CI

Final implementation 991b7de passed
[run 49185866163](https://github.com/hoangv77/drone_project/actions/runs/49185866163):
syntax, deterministic simulation, retained failure replay, offline deployment and
vision steps succeeded. The initial candidate also passed run 49185136022.
The extended job was skipped by the unchanged manual trusted-main gate; it is
not a qualification pass. Delivery-only follow-up CI is identified in the checkpoint.

## Exact remaining qualification requirements

1. Dedicated native Ubuntu access, independently reviewed hardware-free isolation,
   architecture-matched dependencies/binary provenance, CPU allocation and clock
   authority. This is the confirmed infrastructure blocker. Use the
   [non-actuating runbook](phase2d/P0_NATIVE_DIAGNOSTICS.md), not the powered lab.
2. Qualify idle and full diagnostic workload timing with the existing minimum
   recording duration and unchanged 50 ms step/change and 200 ms gap limits,
   retaining startup, slowdown and pause/resume coverage.
3. Independently bound native command/ACK generation through XRCE translation to
   Agent time, including input capping and filter evolution. Retain raw native,
   Agent and ROS brackets/provenance and every failure. Pointwise listener reads,
   callback time and unvalidated rate extrapolation are insufficient.
4. Establish a reviewed operational transaction/session/non-reuse contract across
   repeated commands, duplicates/delay and native consumer/ACK/state writer
   replacement. Local IDs and finite echo addresses do not supply it. Fresh,
   source-newer confirming state and current fences remain mandatory before any
   operational acceptance change could be proposed.

P0A/P0B remain **incomplete**. No hardware, firmware, CM5 runtime, aircraft dynamics,
propulsion, safety-monitor lifecycle or command-authority changes. Physical PX4
1.14.3 remains legacy_1_14_passive telemetry only. Recovery qualification,
historical simulator SIGABRT, the independently owned passive shutdown issue and
ARM64/hardware acceptance remain separate. All physical flight and autonomous
release gates remain closed; diagnostic/regression success grants no flight approval.
