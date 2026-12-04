# Original Phase 2B prompt versus implementation

The verbatim recovered request is in [PROMPT.md](PROMPT.md), from the last turn
of the chat "Investigate throw-launch safety failures". Base is `d358f21`;
development remains on `codex/phase2b-px4-preflight`. No push or merge is allowed
by that prompt.

| Requirement | Implemented evidence and completion criterion |
|---|---|
| Task 1: inspect five blocked trials and pinned native health logic | `PREFLIGHT_ROOT_CAUSE.md`, `analyze_height.py`, `height-analysis.json`, decoded health masks and native probe establish barometer/GNSS datum calibration and the height innovation failure. Root cause committed in `963b94b`, before correction `bc5b2d1`. |
| Task 2: minimum verified correction, preserve guards | Modern SITL `ReadinessDwell` requires ten continuous healthy seconds after mode readiness; resets on failure/gap and has a bounded wait. `ThrowLaunchNode::tick` waits for service/aggregate ARM pending handoff before native confirmation. Handoff reproducer fails before correction (`handoff-before/handoff.xml`); explanation `055e5dd` precedes fix `7d4feed`. |
| Task 3: complete fresh nominal throw | Campaign2 `valid` passes all eight steps, including ACK plus post-command state, native armed lockdown/unlock, release, actual stable LOITER and independent truth. Raw metrics, native ULog, model hashes and review summary are retained. The completion campaign repeats this validation. |
| Task 4: unfavorable orientation after nominal baseline | Campaign2 runs nominal first, then the unchanged adverse case. `RECOVERY_FINDINGS.md` separates contact, late recovery, actual LAND entry, timestamp-ineligible delivered ACKs, motor demand, estimated attitude and independent world pose. Unsafe results remain failures. |
| Task 4: LAND rejection/delay/stale data | `test_flight_mode.py` tests 40–42 and `test_throw_node.py` tests 10–12 plus the uncertain ARM test have explicit current-run assertion markers. Stopped attitude is tested; advancing-old samples are explicitly a Phase 2C gap. |
| Task 5: full qualified workflow | `run_lab_validation.py` performs source snapshot/hashes, pinned schemas, clean build, ROS tests and raw XML, target coverage, simulation tests, five live trials, idle/workload clock checks and terminal-source freshness. Reports preserve each run's actual exit and safety result. |
| Task 5: consolidated deliverables | `REPORT.md`, `TEST_RESULTS.md`, `RECOVERY_FINDINGS.md`, `SETUP.md`, `PHASE2C_PLAN.md` and a verified raw evidence archive consolidate the formerly unfinished handoff. |
| Preserve legacy, firmware, guards and reviewability | No physical controller or firmware changes. `legacy_1_14_passive`, authorization, ACK/source correlation, freshness limits and ground-only guarded disarm remain intact. Physics/configuration hashes match the Phase 2A base. Branch remains isolated for review. |

Task 4 calls for investigating and identifying unresolved recovery blockers.
It does not require claiming an unsafe orientation is recoverable, clearing
uncertain ARM, weakening timestamps, or implementing the proposed Phase 2C
release-envelope/fixture work. Phase completion and flight-safety acceptance
are separate results; an unsafe SITL suite must continue to exit nonzero.
