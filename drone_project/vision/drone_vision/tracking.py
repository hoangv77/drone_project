"""Exact-stamp tracking of a single configured tag in the optical frame."""
import math


class TagTrack:
    """Join detector observations and direct TF samples on integer acquisition time."""

    def __init__(self, max_age_ns, min_margin, max_range):
        if (max_age_ns <= 0 or not math.isfinite(min_margin) or min_margin < 0
                or not math.isfinite(max_range) or max_range <= 0):
            raise ValueError('Expected a positive age and range and a nonnegative finite margin')
        self.max_age_ns = max_age_ns
        self.min_margin = min_margin
        self.max_range = max_range
        self.transforms = {}
        self.stamp = 0
        self.deadline = 0
        self.margin = None
        self.state = 'waiting'
        self.last_now = 0

    def fresh(self, stamp, now):
        return stamp > 0 and 0 <= now - stamp <= self.max_age_ns

    def update_time(self, now, steady):
        if now < self.last_now:
            self.invalidate('clock_reset')
        self.last_now = now
        if self.state in ('waiting_for_transform', 'tracked') and (
                steady >= self.deadline or not self.fresh(self.stamp, now)):
            self.state = 'expired'
            self.margin = None
            self.transforms.pop(self.stamp, None)

    def invalidate(self, reason):
        # A replay seek or clock reset requires a fresh tracker process.
        if self.state != 'clock_reset':
            self.state = reason
            self.margin = None
            self.transforms.clear()

    def observe(self, stamp, now, steady, detections):
        self.update_time(now, steady)
        if self.state == 'clock_reset' or stamp <= self.stamp or not self.fresh(stamp, now):
            return
        self.stamp = stamp
        self.deadline = steady + self.max_age_ns - (now - stamp)
        self.margin = None
        if len(detections) != 1:
            self.state = 'target_absent' if not detections else 'ambiguous_detection'
        else:
            hamming, margin = detections[0]
            if hamming != 0 or not math.isfinite(margin) or margin < self.min_margin:
                self.state = 'low_detection_quality'
            else:
                self.margin = margin
                self.state = 'waiting_for_transform'
                self.match(steady)

    def transform(self, stamp, now, steady, pose):
        self.update_time(now, steady)
        if self.state == 'clock_reset' or stamp < self.stamp or not self.fresh(stamp, now):
            return
        if stamp in self.transforms:
            deadline, _, _ = self.transforms[stamp]
            self.transforms[stamp] = (deadline, 'ambiguous_transform', None)
        else:
            deadline = steady + self.max_age_ns - (now - stamp)
            self.transforms[stamp] = (deadline, *self.validate_pose(pose))
            if len(self.transforms) > 64:
                # Retain the current sample as well as the most recent arrivals.
                oldest = next(key for key in self.transforms if key != self.stamp)
                del self.transforms[oldest]
        if stamp == self.stamp and self.state in (
                'waiting_for_transform', 'tracked', 'invalid_transform', 'ambiguous_transform'):
            self.match(steady)

    def validate_pose(self, pose):
        if pose is not None:
            x, y, z, qx, qy, qz, qw = pose
            if (all(math.isfinite(value) for value in pose) and z > 0
                    and math.hypot(x, y, z) <= self.max_range
                    and abs(math.hypot(qx, qy, qz, qw) - 1.0) <= 0.001):
                return 'tracked', pose
        return 'invalid_transform', None

    def match(self, steady):
        if self.stamp in self.transforms:
            deadline, state, _ = self.transforms[self.stamp]
            self.deadline = min(self.deadline, deadline)
            self.state = state if steady < self.deadline else 'expired'

    def result(self):
        pose = self.transforms[self.stamp][2] if self.state == 'tracked' else None
        return self.stamp, self.state, self.margin, pose
