"""
jello.py - starts the whole Jello desk assistant.

    Microphone --(background thread)--> queue --> Jello brain --> voice, OLED face
    Camera ----> phone detector -> Study Mode rules ----------^
           +---> hand gestures --------------------------------^
    Scheduler (timers, reminders) -----------------------------^

Run from the desk_assistant folder (venv active):
    python jello.py

Keys in the camera window:  q = quit   h = help screen   s = study on/off
"""

import datetime as dt
import queue
import time

import cv2

import config
from assistant.brain.jello import GESTURE_ACTIONS, Jello
from assistant.brain.scheduler import Scheduler
from assistant.events import EventBus
from assistant.hardware.serial_link import SerialLink
from assistant.study.study_mode import StudyMonitor
from assistant.ui.help_screen import render_help
from assistant.vision.camera import Camera
from assistant.vision.gestures import GestureDetector
from assistant.vision.phone_detector import PhoneDetector, ensure_model
from assistant.voice.listener import VoiceListener
from assistant.voice.speaker import Speaker

MAIN_WIN = "Jello"
HELP_WIN = "Jello - How to use"
RED, WHITE, DARK = (40, 40, 230), (255, 255, 255), (25, 25, 25)
GREEN, ACCENT, GREY = (80, 200, 80), (230, 170, 60), (90, 90, 90)


def close_window(name):
    try:
        cv2.destroyWindow(name)
    except cv2.error:
        pass                                    # Window wasn't open: fine


def draw_hud(frame, s):
    """s = small dict of things to show (keeps the function's argument list short)."""
    h, w = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (w, 70), DARK, -1)
    cv2.putText(frame, "JELLO", (20, 47), cv2.FONT_HERSHEY_SIMPLEX, 1.2, ACCENT, 3, cv2.LINE_AA)
    cv2.putText(frame, s["mode"], (170, 47), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                GREEN if s["mode"] == "STUDY" else WHITE, 2, cv2.LINE_AA)
    cv2.putText(frame, s["timer"], (310, 47), cv2.FONT_HERSHEY_SIMPLEX, 0.9, WHITE, 2, cv2.LINE_AA)
    cv2.putText(frame, s["status"], (440, 47), cv2.FONT_HERSHEY_SIMPLEX, 0.7, WHITE, 1, cv2.LINE_AA)
    info = f"voice: {s['voice']}  |  arduino: {'on' if s['arduino'] else 'off'}  |  h = help  q = quit"
    cv2.putText(frame, info, (20, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (210, 210, 210), 1,
                cv2.LINE_AA)

    if s["warning"] and int(time.monotonic() * 2) % 2 == 0:
        cv2.rectangle(frame, (0, h - 120), (w, h - 35), RED, -1)
        cv2.putText(frame, "PHONE DETECTED - BACK TO STUDYING", (40, h - 65),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.3, WHITE, 3, cv2.LINE_AA)


def draw_gesture(frame, count, landmarks, progress):
    """Finger count + a ring that fills while you hold a gesture."""
    if landmarks is None:
        return
    h, w = frame.shape[:2]
    cx, cy = int(landmarks[9].x * w), int(landmarks[9].y * h)
    cv2.circle(frame, (cx, cy), 38, GREY, 3, cv2.LINE_AA)
    if progress > 0:
        cv2.ellipse(frame, (cx, cy), (38, 38), -90, 0, int(360 * progress), ACCENT, 5, cv2.LINE_AA)
    cv2.putText(frame, str(count), (cx - 12, cy + 12), cv2.FONT_HERSHEY_SIMPLEX, 1.2, WHITE, 3,
                cv2.LINE_AA)


def main():
    bus = EventBus()

    # ---------- Output devices ----------
    arduino = SerialLink(config.SERIAL_ENABLED, config.SERIAL_PORT, config.SERIAL_BAUD)
    arduino.attach(bus, timer_event="display.timer")      # Main loop decides what the timer shows
    speaker = Speaker(config.JELLO_VOICE, config.JELLO_RATE)

    # ---------- Brain ----------
    scheduler = Scheduler()
    jello = Jello(bus, speaker, scheduler, config.WAKE_WORDS, config.COMMAND_WINDOW_S)

    # ---------- Inputs ----------
    voice_q = queue.Queue()
    listener = VoiceListener(config.VOSK_MODEL_DIR, voice_q, speaker, config.WAKE_WORDS)
    listener.start()

    detector = PhoneDetector(config.PHONE_MODEL_FILE, config.PHONE_MODEL_URL,
                             config.PHONE_SCORE_THRESHOLD)
    monitor = StudyMonitor(bus, config.TRIGGER_FRAMES, config.CLEAR_FRAMES,
                           config.REWARN_COOLDOWN_S)

    gestures = None
    if config.GESTURES_ENABLED:
        ensure_model(config.HAND_MODEL_FILE, config.HAND_MODEL_URL)
        gestures = GestureDetector(config.HAND_MODEL_FILE, GESTURE_ACTIONS.keys(),
                                   config.GESTURE_HOLD_S, config.GESTURE_COOLDOWN_S)

    # ---------- App state the event handlers can change ----------
    state = {"help": False, "help_until": 0.0, "quit_at": None,
             "status": "Starting...", "voice": "loading", "timer_text": None}

    def set_study(on):
        monitor.set_active(on, time.monotonic())
        jello.study_on = on

    def set_help(show):
        state["help"] = show
        state["help_until"] = time.monotonic() + 40
        if not show:
            close_window(HELP_WIN)

    bus.subscribe("jello.study", set_study)
    bus.subscribe("jello.help", set_help)
    bus.subscribe("jello.quit", lambda: state.update(quit_at=time.monotonic() + 2.5))
    bus.subscribe("status", lambda text: state.update(status=text))
    bus.subscribe("study.warning_started",
                  lambda count: jello.on_phone_warning(dt.datetime.now()))
    bus.subscribe("study.warning_ended", jello.on_speech_finished)

    set_study(False)                                       # Start in Home mode
    jello.face("NORMAL")
    jello.status("Loading voice...")

    was_speaking = False
    with Camera(config.CAMERA_INDEX, config.MIRROR_CAMERA) as cam:
        while True:
            frame = cam.read()
            if frame is None:
                print("Camera stopped sending frames.")
                break
            mono = time.monotonic()
            now = dt.datetime.now()

            # 1) Voice messages from the background thread
            while not voice_q.empty():
                kind, text = voice_q.get()
                if kind == "ready":
                    state["voice"] = "on"
                    jello.say("Hi! I'm Jello. Say: Jello, help, to see what I can do.",
                              face="HAPPY", status="Say 'Jello'")
                elif kind == "partial":
                    jello.on_partial(text, now)
                elif kind == "final":
                    print(f"[voice] heard: {text}")
                    jello.on_transcript(text, now)
                elif kind == "error":
                    state["voice"] = "off"
                    print(f"[voice] {text}")
                    jello.status("Voice off")

            # 2) Timers, reminders, time-outs
            jello.tick(now)

            # 3) Study Mode phone check
            boxes = detector.detect(frame) if monitor.active else []
            monitor.update(phone_seen=bool(boxes), now=mono)
            for b in boxes:
                cv2.rectangle(frame, (b.x, b.y), (b.x + b.w, b.y + b.h), RED, 3, cv2.LINE_AA)

            # 4) Hand gestures
            if gestures:
                count, fired, lm = gestures.process(frame, mono)
                if fired is not None:
                    jello.on_gesture(fired, now)
                draw_gesture(frame, count, lm, gestures.hold.progress(mono))

            # 5) Relax the face when Jello finishes talking
            speaking = speaker.is_speaking()
            if was_speaking and not speaking:
                jello.on_speech_finished()
            was_speaking = speaking

            # 6) What the timer shows: countdown > study time > clock
            left = scheduler.timer_seconds_left(now)
            if left is not None:
                timer_text = f"{left // 60:02d}:{left % 60:02d}"
            elif monitor.active:
                timer_text = monitor.timer_text(mono)
            else:
                timer_text = now.strftime("%I:%M").lstrip("0")
            if timer_text != state["timer_text"]:
                state["timer_text"] = timer_text
                bus.publish("display.timer", text=timer_text)

            # 7) Draw windows
            draw_hud(frame, {"mode": "STUDY" if monitor.active else "HOME",
                             "timer": timer_text, "status": state["status"],
                             "voice": state["voice"], "arduino": arduino.connected,
                             "warning": monitor.warning})
            cv2.imshow(MAIN_WIN, frame)

            if state["help"]:
                if mono > state["help_until"]:
                    set_help(False)
                else:
                    cv2.imshow(HELP_WIN, render_help())

            # 8) Keys and quitting
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("h"):
                set_help(not state["help"])
            if key == ord("s"):
                jello.handle("stop study mode" if monitor.active else "start study mode", now)
            if state["quit_at"] and mono > state["quit_at"]:
                break

    listener.stop()
    speaker.stop()
    detector.close()
    if gestures:
        gestures.close()
    arduino.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
