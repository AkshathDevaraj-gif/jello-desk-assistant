"""
run_study_check.py - STEP 1: webcam phone detection + Study Mode warning.

What you'll see:
    - Live camera view with a red box around any phone
    - Top bar: mode, session timer, a "suspicion" meter filling up while a phone is visible
    - A big red banner (+ Mac sound, + Arduino OLED/LED/buzzer if connected)
      once a phone stays in view for several frames in a row

Keys:  s = toggle Study / Home mode     q = quit

Run from the desk_assistant folder:
    python run_study_check.py

How the pieces connect (each arrow is an event on the bus):
    Camera -> PhoneDetector -> StudyMonitor --events--> screen / Mac sound / Arduino
"""

import subprocess
import time

import cv2

import config
from assistant.events import EventBus
from assistant.hardware.serial_link import SerialLink
from assistant.study.study_mode import StudyMonitor
from assistant.vision.camera import Camera
from assistant.vision.phone_detector import PhoneDetector

RED = (40, 40, 230)
WHITE = (255, 255, 255)
GREY = (90, 90, 90)
DARK = (25, 25, 25)
GREEN = (80, 200, 80)


# ---------------- Mac alert sound (non-blocking) ----------------
def play_mac_sound(**_):
    if config.PLAY_MAC_SOUND:
        # Popen = start it and move on, so the video never freezes while the sound plays
        subprocess.Popen(["afplay", config.MAC_SOUND_FILE],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------- Drawing ----------------
def draw_phones(frame, boxes):
    for b in boxes:
        cv2.rectangle(frame, (b.x, b.y), (b.x + b.w, b.y + b.h), RED, 3, cv2.LINE_AA)
        cv2.putText(frame, f"phone {b.score:.0%}", (b.x, max(20, b.y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, RED, 2, cv2.LINE_AA)


def draw_hud(frame, monitor, now, arduino_connected):
    h, w = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (w, 70), DARK, -1)

    mode = "STUDY MODE" if monitor.active else "HOME"
    cv2.putText(frame, mode, (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.1,
                GREEN if monitor.active else WHITE, 2, cv2.LINE_AA)

    if monitor.active:
        cv2.putText(frame, monitor.timer_text(now), (270, 45),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.1, WHITE, 2, cv2.LINE_AA)

        # Suspicion meter: fills as the "phone seen" streak approaches the trigger
        x0, x1, y = 420, 640, 35
        cv2.rectangle(frame, (x0, y - 8), (x1, y + 8), GREY, -1)
        fill = int(x0 + (x1 - x0) * monitor.trigger_progress())
        if fill > x0:
            cv2.rectangle(frame, (x0, y - 8), (fill, y + 8), RED, -1)
        cv2.putText(frame, f"warnings: {monitor.warning_count}", (660, 45),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, WHITE, 1, cv2.LINE_AA)

    status = "Arduino: on" if arduino_connected else "Arduino: off"
    cv2.putText(frame, f"{status}  |  s = study/home  |  q = quit", (w - 430, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1, cv2.LINE_AA)

    # Flashing warning banner (on for half a second, off for half a second)
    if monitor.warning and int(now * 2) % 2 == 0:
        cv2.rectangle(frame, (0, h - 110), (w, h), RED, -1)
        cv2.putText(frame, "PHONE DETECTED - BACK TO STUDYING", (40, h - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, WHITE, 3, cv2.LINE_AA)


# ---------------- Main ----------------
def main():
    bus = EventBus()

    # Optional hardware: connects if an Arduino is plugged in, otherwise does nothing
    arduino = SerialLink(config.SERIAL_ENABLED, config.SERIAL_PORT, config.SERIAL_BAUD)
    arduino.attach(bus)

    # Console log + Mac sound for warnings (these work with or without the Arduino)
    bus.subscribe("study.warning_started", lambda count: print(f"[study] Warning #{count}"))
    bus.subscribe("study.warning_started", play_mac_sound)
    bus.subscribe("study.warning_ended", lambda: print("[study] Phone gone - warning cleared"))

    detector = PhoneDetector(config.PHONE_MODEL_FILE, config.PHONE_MODEL_URL,
                             config.PHONE_SCORE_THRESHOLD)
    monitor = StudyMonitor(bus, config.TRIGGER_FRAMES, config.CLEAR_FRAMES,
                           config.REWARN_COOLDOWN_S)

    with Camera(config.CAMERA_INDEX, config.MIRROR_CAMERA) as cam:
        monitor.set_active(True, time.monotonic())      # Start in Study Mode
        bus.publish("status", text="Watching desk...")

        while True:
            frame = cam.read()
            if frame is None:
                print("Camera stopped sending frames.")
                break
            now = time.monotonic()

            boxes = detector.detect(frame) if monitor.active else []
            monitor.update(phone_seen=bool(boxes), now=now)

            draw_phones(frame, boxes)
            draw_hud(frame, monitor, now, arduino.connected)
            cv2.imshow("Desk Assistant - Study Check", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("s"):
                monitor.set_active(not monitor.active, now)
                bus.publish("status", text="Watching desk..." if monitor.active else "Idle")

    detector.close()
    arduino.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
