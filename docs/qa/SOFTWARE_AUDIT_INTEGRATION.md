# Software audit integration

## Branch inputs

| Input | Fetched SHA |
| --- | --- |
| `main` | `2d563045a136a0433f8ad4944f221905f001fabb` |
| `audit/cm5-firmware-compatibility` | `ccd607918f46d3fc60a3da4db508c9d14300fc2f` |
| `audit/phase2d-vision-validation` | `d249eafb65f5c5d0e1f44eb9e494347de7fca521` |

The branch starts directly from current main. It incorporates reviewed audit
documentation, offline diagnostics, fixtures and standalone vision code.
The Phase 7B deployment implementation remains on its audit branch. The
integration work used an isolated checkout to preserve the existing local
changes. The release policy is the existing [release gate document](phase8_5/RELEASE_GATES.md).

The NxtPX4v2 follow-up starts at `f2454404898f8439cf17742b0137bd1f28ffe388`
and reviewed all three branch inputs above plus the integration branch itself
and `codex/phase7b-cm5-dds-transport` at
`bacee141c4859fc510e360e357de509b64a833cf`. Phase 7B remains the verified
physical release. The follow-up changes documentation only.

## Findings and acceptance gaps

| Area | Software evidence | Acceptance gap |
| --- | --- | --- |
| HKUST firmware | NxtPX4v2 identified. The official `hkust_nxt-dual` target matches the console identity and historical GPS TTY. The vendor added Nxt-Dual in the immediate child of the reported 1.14.3 hash. The Nxt target and legacy DDS contract are independently supported by source. | Exact installed image and build manifest remain open. Dedicated GPS wiring precedes live diagnostics. Keep Phase 7B passive and evaluate v1.18.0 in a separate offline profile. [Build verification](cm5_firmware_audit/NXTPX4V2_BUILD_VERIFICATION.md) · [Roadmap](cm5_firmware_audit/NEXT_STEPS.md) |
| SITL ACK, readiness and recovery | Verified archive and all five indexed members. The archived adapter test produced 44 dispatches and 11 ignored ACK rows; request 80 had a source stamp 80,000 μs before its actual dispatch fence. The separate command 401 run had a nearby ACCEPTED wire ACK at +7.314 ms against its coordinator log and zero adapter dispatch rows. Re-evaluated retained readiness, armed FAULT and unconfirmed below-threshold cases as failures. Added trace of first blockers, dwell resets and gaps for future runs. | The trigger for historical clock divergence, the exact later command 401 rejection path and the first cause of repeated readiness loss remain unestablished. No fresh qualified flight or measured recovery envelope. [Clock and readiness](phase2d/CLOCK_INVESTIGATION.md) · [Recovery](phase2d/RECOVERY_EVIDENCE_REVIEW.md) |
| Phase 7B recovery | Linux fixtures simulate a stale passive sample gate and a first-activation startup failure. They assert the failed exit survives rollback, an inactive predecessor stays stopped, and a failed first activation leaves no startable release. Existing interruption/corrupt-journal fixtures remain in use. | On-target cold boot, UART reconnect, power-cut recovery, verified rollback predecessor, soak and full freshness remain open. [Phase 7B acceptance](cm5_firmware_audit/PHASE7B_ACCEPTANCE.md) |
| AprilTag | Integer stamp identity and a dedicated detector transform feed support an opt-in optical observation with explicit invalidity and steady expiry. The recorded photo suite matched 29 of 47 annotated tags with no unexpected detections, using surrogate camera intrinsics. | Calibrated metric pose, field range, transform calibration and uncertainty remain unverified. The tracker uses an isolated trusted ROS graph. [Replay fixtures](vision_navigation_audit/APRILTAG_TEST_RESULTS.md) · [Tracker](../../drone_project/vision/README.md#standalone-exact-stamp-tracker) |
| Mission progress | Design only. The legacy DDS map lacks mission result. At the vendor source pin, MAVLink mission-current and item-reached serializers fill only the sequence. Proposed capture preserves plan identity, route completion, takeover, stale evidence and unknown return cause. | Installed firmware transport evidence, plan/session binding, terminal completion and safe return evidence remain open. [Observer contract](vision_navigation_audit/NATIVE_MISSION_PROGRESS_CONTRACT.md) |

## Offline checks

Runs used disconnected ARM64 Ubuntu 22.04 containers, an existing ROS 2
Humble image, localhost DDS and no device passthrough. The firmware pins
supplied schema Git objects. The pinned Gazebo models supplied only files
for generated model verification.

| Check | Result |
| --- | --- |
| Standalone `drone_vision` build and suite | Build passed, 21 tests passed. The tracker test compares the published stamp against both source messages, checks loss on a second TF publisher, and checks reacquisition and expiry. |
| Simulation deterministic suite | 38 passed, including generated motor allocation with pinned Gazebo model data and the readiness trace. |
| Phase 2D diagnostics and retained evidence | 6 passed. The archive and all five indexed members matched. The clock replay also rejected overwriting previous evidence. |
| CM5 deployment and exact schema fixtures | 37 passed, two skips in this suite. The disconnected passive launch runs separately under the built overlays. The real systemd user-manager restart fixture was skipped. All 15 deployment Data/Linux shell checks passed on final recheck. |
| Legacy companion ROS profile | Four packages built, 184 exact schemas verified, 103 cases reported by colcon with zero errors, failures or skips. The separate disconnected passive launch and service interlock test passed. |
| Modern companion ROS profile | Four packages built, 272 exact schemas verified, 155 cases reported by colcon with zero errors, failures or skips. The separate disconnected passive launch and service interlock test passed. |
| Static checks | Python compilation, shell syntax, staged diff whitespace and local Markdown links passed. The initial macOS compile attempt used a restricted cache path. Compilation passed with the cache redirected into scratch storage. |

The retained unsafe or incomplete flight attempts stay in the evidence index.
See the [historical index](phase2d/EVIDENCE_INDEX.json) and
[archived raw evidence](phase2c/evidence/RAW_EVIDENCE_MANIFEST.json).
No fresh clock-qualified SITL campaign was run in this offline session.
Controller, serial and service lifecycle acceptance remains open.

## Handoffs

- Firmware owner and hardware student obtain the build manifest and PCB
  subrevision. The dedicated GPS module awaits wiring. The hardware student owns
  ESC wiring, motor tests and powered actuation. Live GPS testing follows
  physical wiring and the approved hardware procedure.
- CM5 operator records the current state and a verified predecessor in the
  approved Phase 7B environment before the cold-boot, reconnect, recovery and
  soak checks.
- Simulation owner captures qualified readiness, exact adapter terminal and
  independent clock observations before reviewing ACK changes. Recovery remains
  subject to the existing release envelope, contact and failure gates.
- Vision owner records calibrated target ground truth. PX4/QGC reviewer
  supplies a passive mission replay with verified plan/session provenance.
