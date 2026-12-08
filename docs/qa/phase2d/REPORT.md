# Phase 2D safety investigation

The audit branch starts at `2d56304` on `origin/main`, the latest Phase 2C
implementation. Phase 2C started from `c622991` and used modern PX4
`97a3c7f01793e2b0b9e5a30425b8e88e69741f27`. The CM5 deployment work is
outside this branch. [Phase 2C report](../phase2c/REPORT.md)

| Question | Disposition |
|---|---|
| Why did historical recovery requests lose confirmation? | Native/Gazebo time diverged from Agent wall time, and the filtered XRCE map lagged. Delivered ACK source stamps fell behind the request. An actual adapter regression separately demonstrates rejection at an 80 ms old dispatch fence. |
| Why did the later nominal preflight stop? | A command 401 ACCEPTED wire ACK was observed near the coordinator request, and the command ended in ACK_TIMEOUT before ARM. That run lacks the adapter fence/receipt trace needed to identify the predicate. |
| Why did a different nominal run fail before START? | The continuous readiness window never qualified. Earlier Phase 2B native calibration transients are established, but the exact gate that repeatedly invalidated dwell in this later run remains unknown. |
| What does the successful later nominal show? | One qualified run reached fresh airborne LOITER. Failed readiness, ACK, and adverse recovery results remain in the acceptance record. |
| Can the adverse results justify changing the controller? | The pose teleport and provisional dynamics lack the observability and physical evidence needed to do so. The powered armed FAULT remains a failed historical trial. |

Phase 2D extended the offline ACK analyzer to identify the exact logged failure
predicates and bind each row to its source trace. It reprocessed verified
archived evidence and exercised separate deterministic failure cases. The
flight stack, simulator fixtures, command guards, and flight acceptance rules
were preserved. Fresh testing also exercised the standalone vision pipeline.
Live SITL qualification remains necessary before interpreting a new powered
result. [Test results](TEST_RESULTS.md) · [Remaining blockers](REMAINING_BLOCKERS.md) ·
[Vision and navigation audit](../vision_navigation_audit/VISION_STATUS.md)

## Evidence index

- [Clock investigation](CLOCK_INVESTIGATION.md)
- [ACK diagnostics and reproduction](ACK_DIAGNOSTICS.md)
- [Recovery evidence review](RECOVERY_EVIDENCE_REVIEW.md)
- [Tests and environment](TEST_RESULTS.md)
- [Prioritized roadmap](../vision_navigation_audit/REMAINING_SOFTWARE_TASKS.md)
