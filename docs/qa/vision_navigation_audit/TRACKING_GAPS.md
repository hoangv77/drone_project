# Tracking gaps

The raw array and optical TF are separate streams. The optional validated
array checks one expected detector identity, calibrated acquisition time,
tag allowlisting and exact-time body-to-optical TF. The producer's checks
are input validation. The consumer still needs to obtain the tag-specific
transform for that same observation and relate it to the configured family,
ID, physical size, and unique child frame. An empty accepted array means
no target for that frame. Detect expiry if arrays stop altogether. Treat an
older retained tag transform as historical when this frame lacks a target.
[Camera gate](../../../drone_project/vision/drone_vision/camera_gate.py)

A standalone non-actuating consumer needs explicit target identity and
transform authority, calibrated pose error limits, finite rotation/range
and image-quality checks, timestamp epoch/seek behavior, uncertainty,
and a defined policy for ambiguous, duplicate, missing, stale, and
reacquired targets. Validate against ground truth across distance, angle,
motion and lighting. Publish observation quality and validity independently
of any flight-permission channel. Only reviewed evidence can justify a
future mission-stage producer. [Vision status](VISION_STATUS.md)
