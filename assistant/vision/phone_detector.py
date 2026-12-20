"""
phone_detector.py - finds phones in a webcam frame using a pre-trained AI model.

The model (EfficientDet-Lite0) can recognize 80 kinds of everyday objects.
We tell MediaPipe to only report "cell phone", which makes the results
simpler and ignores everything else on your desk.

Input:  one BGR frame from OpenCV
Output: a list of PhoneBox objects (position + confidence), empty if no phone
"""

import os
import sys
import time
import urllib.request
from dataclasses import dataclass

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision


@dataclass
class PhoneBox:
    x: int          # Top-left corner, in pixels
    y: int
    w: int          # Width and height, in pixels
    h: int
    score: float    # Model confidence, 0.0 - 1.0


def ensure_model(path, url):
    """Download the model once. If Python's SSL fails (common on Macs), print the curl fix."""
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    print("Downloading phone-detection model (one time only)...")
    try:
        urllib.request.urlretrieve(url, path)
    except Exception as err:
        print("Download failed:", err)
        print("Run this from the desk_assistant folder, then start again:")
        print(f"  curl -L -o models/{os.path.basename(path)} {url}")
        sys.exit(1)


class PhoneDetector:
    def __init__(self, model_path, model_url, score_threshold=0.4):
        ensure_model(model_path, model_url)
        options = vision.ObjectDetectorOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model_path),
            running_mode=vision.RunningMode.VIDEO,   # Frames arrive in order, with timestamps
            score_threshold=score_threshold,
            category_allowlist=["cell phone"],       # Only report phones
            max_results=3,
        )
        self.detector = vision.ObjectDetector.create_from_options(options)
        self._start = time.monotonic()
        self._last_ts = -1

    def detect(self, frame_bgr):
        """Run the model on one frame and return the phones it found."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)     # MediaPipe wants RGB
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # VIDEO mode requires timestamps (ms) that always increase
        ts = max(int((time.monotonic() - self._start) * 1000), self._last_ts + 1)
        self._last_ts = ts

        result = self.detector.detect_for_video(image, ts)

        boxes = []
        for det in result.detections:
            bb = det.bounding_box
            boxes.append(PhoneBox(bb.origin_x, bb.origin_y, bb.width, bb.height,
                                  det.categories[0].score))
        return boxes

    def close(self):
        self.detector.close()
