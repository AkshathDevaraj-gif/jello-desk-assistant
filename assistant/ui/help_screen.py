"""
help_screen.py - the "how to use Jello" guide for new users.

Opens when you say "Jello, help" or "Jello, open hand commands",
or press H in the camera window. Closes with "Jello, close help",
pressing H again, or by itself after 40 seconds.
"""

import numpy as np
import cv2

from assistant.brain.jello import GESTURE_ACTIONS

VOICE_COMMANDS = [
    ("Jello, what time is it?", "tells the time"),
    ("Jello, what's the date?", "tells today's date"),
    ("Jello, set a timer for 10 minutes", "countdown timer"),
    ("Jello, how much time is left on the timer?", ""),
    ("Jello, remind me to stretch in 20 minutes", "reminder"),
    ("Jello, remind me at 7 pm to call mom", "reminder at a time"),
    ("Jello, what are my reminders?", ""),
    ("Jello, start study mode / stop study mode", "phone watch"),
    ("Jello, tell me a joke / tell me a fact", ""),
    ("Jello, stop", "stop talking"),
    ("Jello, goodbye", "quit"),
]

BG = (30, 24, 20)
ACCENT = (230, 170, 60)
WHITE = (240, 240, 240)
GREY = (170, 170, 170)


def render_help():
    img = np.full((700, 900, 3), BG, dtype=np.uint8)
    font = cv2.FONT_HERSHEY_SIMPLEX

    cv2.putText(img, "Hi, I'm Jello!", (30, 55), font, 1.3, ACCENT, 3, cv2.LINE_AA)
    cv2.putText(img, "Start every voice command with \"Jello\".", (30, 90),
                font, 0.65, GREY, 1, cv2.LINE_AA)

    y = 135
    cv2.putText(img, "VOICE", (30, y), font, 0.75, ACCENT, 2, cv2.LINE_AA)
    y += 32
    for phrase, note in VOICE_COMMANDS:
        cv2.putText(img, phrase, (40, y), font, 0.6, WHITE, 1, cv2.LINE_AA)
        if note:
            cv2.putText(img, note, (560, y), font, 0.55, GREY, 1, cv2.LINE_AA)
        y += 28

    y += 15
    cv2.putText(img, "HAND GESTURES  (hold steady for 1 second)", (30, y),
                font, 0.75, ACCENT, 2, cv2.LINE_AA)
    y += 32
    for count, (_, description) in sorted(GESTURE_ACTIONS.items()):
        cv2.putText(img, description[0].upper() + description[1:], (40, y),
                    font, 0.6, WHITE, 1, cv2.LINE_AA)
        y += 28

    cv2.putText(img, "Say \"Jello, close help\" or press H to close", (30, 680),
                font, 0.55, GREY, 1, cv2.LINE_AA)
    return img
