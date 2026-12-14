# P0E native clock and ACK evidence qualification

December 13, 2026. Baseline: `53a88c768e98b988918c2118d2a5ff24f12df4f2`.
Branch: `codex/p0-native-clock-ack-validation`. P0A and P0B remain open;
physical flight and autonomous release gates remain closed.

## Prior proposals and baseline

Fetched origin before branching; the published P0 baseline still equals the
previously reviewed commit above. The checkout was clean. No branches merged.

| Proposal | Fetched tip | Incorporation |
|---|---|---|
| codex/development-sitl-clock-ack | 09b8a60 | Ancestor: pointwise native clock observer, isolated probes and offline proof already present |
| codex/development-sitl-safety-qualification | ba71a7d | Ancestor: readiness, replay and supervisor guards already present |
| codex/development-preflight-sitl | a75b2ce | Ancestor: adapter lifecycle observations already present |
| codex/development-stack-remediation | 2fed67a | Ancestor: finite native return-address echo, route/readiness and terminal evidence checks already present |
| audit/phase2d-vision-validation | d249eaf | Not an ancestor; compared relevant diagnostic files. Baseline contains later malformed-log checks, lifecycle parsing, native echo and clock replay. No duplicate implementation imported |

Read the P0 report/checkpoint, development remediation/preflight reports,
Phase 2C clock analysis, native Linux runbook, December 10 follow-up and
release gates. Historical observations retain their original scope and verdicts.
The earlier echo distinguished two addresses but failed both timestamp fences.
Its finite UUID-derived slot is not an operational transaction protocol.

## Investigation hypothesis

Malformed numeric observations or duplicate observations with the same claimed
identity must not establish a unique offline proof. Minimum evidence: focused
deterministic counterexamples before correction, then passing regressions.
Separately, native qualification needs a reachable dedicated Ubuntu runner;
stable Windows/WSL clocks cannot supply a native-to-Agent event-time bound.

## Environment discovery

Local host is Windows; the sole registered distribution is Ubuntu-22.04 WSL2
with kernel `6.18.58.1-microsoft-standard-WSL2`. Existing Humble, modern/legacy
overlays, pinned PX4 checkout, replay venv and Agent v2.4.2 binary are present.
The saved `drone_project` Cloud environment is ready but `runnable=false`;
generic runnable defaults have no repository or qualified runner provenance.
No user SSH configuration supplied a native runner. The self-hosted workflow
label `[linux, x64, px4-sitl]` is a scheduling requirement, not proof of an
online machine or access. No native runner has been established accessible.

No dependency installation, PX4 rebuild, physical endpoint access, powered
campaign, CM5 modification or safety-monitor lifecycle change is authorized
by this investigation. Continue with cached disconnected tests and prepare
native prerequisites; retain the 50 ms step/change and 200 ms gap limits.

Further findings, exact executions and final revision references follow in
the delivery update. This initial consolidation is not a qualification pass.
