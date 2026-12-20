"""
config.py - every setting you might want to tune lives here.

Keeping settings in one file means you never have to dig through
the code to change a threshold, a pin or a port. Each module reads
only the values it needs.
"""

import os

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(PROJECT_DIR, "models")

# ---------------- Camera ----------------
CAMERA_INDEX = 0          # 0 = built-in MacBook camera
MIRROR_CAMERA = True      # Flip like a mirror so it feels natural

# ---------------- Phone detection ----------------
# EfficientDet-Lite0: Google's recommended general object detector.
# It was trained on the COCO dataset, which includes a "cell phone" class.
PHONE_MODEL_FILE = os.path.join(MODELS_DIR, "efficientdet_lite0.tflite")
PHONE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/object_detector/"
    "efficientdet_lite0/float16/1/efficientdet_lite0.tflite"
)
PHONE_SCORE_THRESHOLD = 0.40   # How sure the model must be (0-1). Raise if you get false alarms.

# ---------------- Study Mode rules ----------------
TRIGGER_FRAMES = 8        # Phone seen this many frames IN A ROW -> warning (~0.3 s at 25 fps)
CLEAR_FRAMES = 20         # Phone gone this many frames in a row -> warning ends
REWARN_COOLDOWN_S = 5.0   # After a warning ends, wait this long before another can start

# ---------------- Mac alert sound (works without the Arduino) ----------------
PLAY_MAC_SOUND = True
MAC_SOUND_FILE = "/System/Library/Sounds/Funk.aiff"

# ---------------- Arduino (optional) ----------------
SERIAL_ENABLED = True     # False = never try to connect
SERIAL_PORT = None        # None = auto-detect, or e.g. "/dev/cu.usbserial-1130"
SERIAL_BAUD = 115200      # Must match Serial.begin() in desk_status.ino

# ================= Jello (wake word + voice + gestures) =================
# Words the speech recognizer might hear when you say "Jello".
# If Jello doesn't wake up, watch the terminal to see what it heard and add that word.
WAKE_WORDS = ["jello", "jell", "jelly", "yellow", "gallo"]
COMMAND_WINDOW_S = 10.0       # After a bare "Jello", how long to wait for the command

# Offline speech model (Vosk, ~40 MB, English)
VOSK_MODEL_DIR = os.path.join(MODELS_DIR, "vosk-model-small-en-us-0.15")

# Jello's voice (Mac text-to-speech). List voices with:  say -v '?'
JELLO_VOICE = "Samantha"      # Try "Daniel", "Karen", "Moira", "Fred", "Zarvox" (robot), ...
JELLO_RATE = 200              # Words per minute (normal is about 175-200)

# Hand gestures
GESTURES_ENABLED = True
HAND_MODEL_FILE = os.path.join(MODELS_DIR, "hand_landmarker.task")
HAND_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
                  "hand_landmarker/float16/1/hand_landmarker.task")
GESTURE_HOLD_S = 1.5          # Hold a gesture this long to trigger it
GESTURE_COOLDOWN_S = 2.5      # Minimum time between gestures
