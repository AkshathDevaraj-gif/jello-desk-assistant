"""
gestures.py - counts raised fingers and fires a gesture when you HOLD it steady.

Two parts:
    GestureHold   - pure logic: "has the same finger count been held for 1 second?"
                    (no camera, so it can be tested with fake numbers)
    GestureDetector - camera part: MediaPipe hand tracking + finger counting
                      (same method as your finger_counter.py project)

Why hold-to-trigger? Your hand moves constantly while you work. Requiring
a steady 1-second hold, plus a cooldown, stops random hand movements from
triggering commands. After a gesture fires, you must change or drop your
hand before the same gesture can fire again.
"""

import math
import time

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

FINGER_TIPS = [8, 12, 16, 20]
FINGER_PIPS = [6, 10, 14, 18]


class GestureHold:
    def __init__(self, valid_counts, hold_s=1.0, cooldown_s=2.5):
        self.valid = set(valid_counts)
        self.hold_s = hold_s
        self.cooldown_s = cooldown_s
        self.current = None       # Count we're currently watching
        self.since = 0.0          # When that count started
        self.fired = False        # Already fired for this hold?
        self.last_fire = -1e9

    def update(self, count, now):
        """Feed the finger count each frame (None = no hand). Returns a count when a gesture fires."""
        if count != self.current:
            self.current, self.since, self.fired = count, now, False
            return None
        if (count in self.valid and not self.fired
                and now - self.since >= self.hold_s
                and now - self.last_fire >= self.cooldown_s):
            self.fired = True
            self.last_fire = now
            return count
        return None

    def progress(self, now):
        """0.0-1.0: how far through the hold the current gesture is (for the on-screen ring)."""
        if self.current not in self.valid or self.fired:
            return 0.0
        return min(1.0, (now - self.since) / self.hold_s)


def _dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def count_fingers(lm):
    """Same rules as finger_counter.py: tips above knuckles, thumb sticks out."""
    count = sum(1 for tip, pip in zip(FINGER_TIPS, FINGER_PIPS) if lm[tip].y < lm[pip].y)
    if _dist(lm[4], lm[17]) > _dist(lm[3], lm[17]):
        count += 1
    return count


class GestureDetector:
    def __init__(self, model_path, valid_counts, hold_s=1.0, cooldown_s=2.5):
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6,
            min_tracking_confidence=0.5,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)
        self.hold = GestureHold(valid_counts, hold_s, cooldown_s)
        self._start = time.monotonic()
        self._last_ts = -1

    def process(self, frame_bgr, now):
        """Returns (finger_count or None, fired_count or None, landmarks or None)."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        ts = max(int((time.monotonic() - self._start) * 1000), self._last_ts + 1)
        self._last_ts = ts
        result = self.landmarker.detect_for_video(image, ts)

        if not result.hand_landmarks:
            self.hold.update(None, now)
            return None, None, None
        lm = result.hand_landmarks[0]
        count = count_fingers(lm)
        return count, self.hold.update(count, now), lm

    def close(self):
        self.landmarker.close()
