# AprilTag software validation

The isolated Humble test starts the repository's vision launch and feeds
recorded grayscale pixels and synchronized CameraInfo. The synthetic CameraInfo
keeps the image path testable without asserting the original camera's
intrinsics. A detection is matched to an unused reference polygon if its ID
equals the reference ID and its center lies inside that polygon. The test
requires at least one match and zero unexpected detections per photo.
Missing annotated tags are counted and reported. This is a software
integration test with the default decimation and Hamming configuration.

| Recorded NASA Swarmathon fixture | Reference marks | Matched | Missed | Unexpected |
|---|---:|---:|---:|---:|
| `33369213973_9d9bb4cc96_c.jpg` | 12 | 9 | 3 | 0 |
| `34085369442_304b6bafd9_c.jpg` | 25 | 13 | 12 | 0 |
| `34139872896_defdb2f8d9_c.jpg` | 10 | 7 | 3 | 0 |
| Total | 47 | 29 | 18 | 0 |

All reference tags in these fixtures use 36h11 ID 0. Spatial matches therefore
matter and the image set cannot test operational identity selection. Existing
synthetic ROS tests verify IDs 0 and 1, blank scenes, invalid calibration,
staleness, disconnection, exact optical stamp, and the transform requirement.
No calibrated absolute pose errors, field accuracy, or landing range limits
were measured. [Vision status](VISION_STATUS.md) · [Evidence index](../phase2d/EVIDENCE_INDEX.json)

The photographs and annotations came from the AprilRobotics regression
fixture directory, pinned to `b7c0ebe9aa20f82ec7a828579004f9e706bfecd9`.
That directory attributes the photos to NASA Kennedy and identifies their
CC BY-SA 2.0 license. Images remain in the external fixture checkout.
[AprilRobotics fixture provenance](https://github.com/AprilRobotics/apriltag/tree/b7c0ebe9aa20f82ec7a828579004f9e706bfecd9/test/data)

## Reproduce in an isolated Humble environment

Run from the audit repository root, with the packaged OpenCV, NumPy,
apriltag_ros, cv_bridge, and FFmpeg installed. Fetch fixtures ahead of time
for an offline runtime. The test uses localhost domain 91. Use an isolated
environment with no live camera or flight processes.

```bash
out=$(mktemp -d)
git init "$out/apriltag"
git -C "$out/apriltag" fetch --depth=1 https://github.com/AprilRobotics/apriltag.git \
  b7c0ebe9aa20f82ec7a828579004f9e706bfecd9
git -C "$out/apriltag" checkout --detach FETCH_HEAD
source /opt/ros/humble/setup.bash
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 ROS_LOCALHOST_ONLY=1
colcon --log-base "$out/log" build --build-base "$out/build" --install-base "$out/install" \
  --base-paths drone_project/vision --packages-select drone_vision
source "$out/install/local_setup.bash"
PHASE8_TEST_ROS=1 PHASE2D_APRILTAG_FIXTURES="$out/apriltag/test/data" \
  python3 -m unittest discover -s drone_project/vision/test -v
```
