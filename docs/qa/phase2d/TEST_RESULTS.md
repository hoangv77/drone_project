# Phase 2D test results

Baseline `2d56304` from `origin/main`. Phase 2D changes the offline ACK
analyzer, camera timestamp handling and vision tests. The test inputs and
compact execution results are indexed in [EVIDENCE_INDEX.json](EVIDENCE_INDEX.json).

| Executed check | Result | Scope |
|---|---|---|
| Phase 2D ACK analyzer unit tests, macOS | 3 passed | Boundary equality, replay, identity, future receipt, missing fields, log hash and line attribution |
| Simulation deterministic suite, macOS | 36 passed, 1 skipped | Installed PX4 source needed for the generated motor allocation check |
| Vision suite, macOS | 8 passed, 5 skipped | Five ROS integration tests need the Humble overlay, including one opt-in photo fixture test |
| Baseline isolated Humble vision build and suite | Build passed; 11 passed | Unchanged baseline source, ARM64 Jammy container |
| First changed vision build and suite | Build passed; recorded replay failed on all three input subtests before publishing | The fixture projected 13 values into the 12-element CameraInfo `P` array. The run is retained in the evidence index. |
| Corrected vision build and full Humble suite | Build passed; 13 passed | Fresh standalone package overlay, live ROS image path, TF/provenance, invalid-input, SQLite bag/replay, H.264 and interruption tests |
| Archived clock and adapter replay | Passed | Verified archive hash and five member digests. Parsed 44 dispatches and 11 ignored rows from the adapter test. The separately retained 401 timeout still has zero adapter trace rows. |
| Existing-output refusal | Expected failure with the original result file digest preserved | Offline analyzer does not overwrite evidence. |
| Documentation links and patch whitespace | Passed | Relative paths in both audit deliverable directories; external technical references use the pinned or versioned primary source. |

## Environment and qualification

Portable checks ran on the Mac using Python 3. The standalone vision
package was rebuilt on ARM64 Ubuntu 22.04 under Docker, with network disabled
at container level, ROS 2 Humble, localhost-only DDS domain 91, and no device
passthrough. Installed dependencies included apriltag_ros 3.4.0,
apriltag_msgs 2.0.2, OpenCV 4.5.4, cv_bridge 3.2.1 and FFmpeg 4.4.2.
The baseline and final ROS integrations started only test camera/vision and
recording processes. [Recorded replay and commands](../vision_navigation_audit/APRILTAG_TEST_RESULTS.md)

Historical flight records come from qualified WSL windows stated in
[Phase 2C results](../phase2c/TEST_RESULTS.md). The Phase 2D runs are
deterministic clock/trace analysis and hardware-free vision tests. A fresh
clock-qualified SITL flight, PX4 build or flight-control package rebuild was
outside the changed scope. The old aircraft model, accepted nominal result,
failed readiness/ACK attempts and adverse flight failures retain their
original scope. [Clock limits](CLOCK_INVESTIGATION.md)
