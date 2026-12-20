"""
camera.py - opens the webcam and hands out frames.

Every vision feature (phone detection now, gestures later) gets its
frames from here, so the camera is opened in exactly one place.
"""

import cv2


class Camera:
    def __init__(self, index=0, mirror=True):
        self.index = index
        self.mirror = mirror
        self.cap = None

    def open(self):
        self.cap = cv2.VideoCapture(self.index)
        if not self.cap.isOpened():
            raise RuntimeError(
                "Couldn't open the camera. On a Mac: System Settings > Privacy & Security > "
                "Camera, and allow Terminal (or VS Code). Or try CAMERA_INDEX = 1 in config.py."
            )
        return self

    def read(self):
        """Returns one BGR frame (a NumPy array), or None if the camera stopped."""
        ok, frame = self.cap.read()
        if not ok:
            return None
        return cv2.flip(frame, 1) if self.mirror else frame

    def close(self):
        if self.cap is not None:
            self.cap.release()

    # "with Camera() as cam:" support, so the camera is always released
    def __enter__(self):
        return self.open()

    def __exit__(self, *exc):
        self.close()
