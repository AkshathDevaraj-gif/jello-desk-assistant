"""
Tests for Jello's brain: command parsing, scheduler, wake word logic, gestures.
No microphone, camera or Arduino needed. Run from the desk_assistant folder:

    python -m tests.test_jello
"""

import datetime as dt

from assistant.brain.commands import parse_command, read_number
from assistant.brain.jello import Jello
from assistant.brain.scheduler import Scheduler
from assistant.events import EventBus
from assistant.vision.gestures import GestureHold

NOW = dt.datetime(2026, 12, 19, 21, 0, 0)       # A fixed "now": Saturday 9:00 PM


class FakeSpeaker:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)

    def is_speaking(self):
        return False

    def stop(self):
        pass


def make_jello():
    bus = EventBus()
    events = []
    for name in ("face", "status", "jello.study", "jello.help", "jello.quit"):
        bus.subscribe(name, lambda name_=name, **d: events.append((name_, d)))
    speaker = FakeSpeaker()
    sched = Scheduler()
    jello = Jello(bus, speaker, sched, ["jello", "jelly"], command_window_s=6)
    return jello, speaker, sched, events


# ---------------- Parsing ----------------
def test_numbers():
    assert read_number(["twenty", "five", "minutes"], 0) == (25, 2)
    assert read_number(["ten"], 0) == (10, 1)
    assert read_number(["a", "minute"], 0) == (1, 1)
    assert read_number(["15"], 0) == (15, 1)


def test_time_vs_timer():
    assert parse_command("what time is it", NOW).name == "time"
    assert parse_command("set a timer for twenty five minutes", NOW).args == {"seconds": 1500}
    assert parse_command("cancel the timer", NOW).name == "cancel_timer"
    assert parse_command("how much time is left on the timer", NOW).name == "timer_left"


def test_reminder_in():
    i = parse_command("remind me to drink water in ten minutes", NOW)
    assert i.name == "reminder", i
    assert i.args["message"] == "drink water", i.args
    assert i.args["due"] == NOW + dt.timedelta(minutes=10)

    i = parse_command("remind me in half an hour to stretch", NOW)
    assert i.args["message"] == "stretch" and i.args["due"] == NOW + dt.timedelta(minutes=30), i


def test_reminder_at():
    i = parse_command("remind me at seven thirty a m to study", NOW)
    assert i.args["due"] == dt.datetime(2026, 12, 20, 7, 30), i.args
    assert i.args["message"] == "study", i.args
    # No am/pm at 9 PM: "at ten" should mean 10 PM tonight (the next ten o'clock)
    i = parse_command("remind me to call mom at ten", NOW)
    assert i.args["due"] == dt.datetime(2026, 12, 19, 22, 0), i.args
    assert i.args["message"] == "call mom", i.args


def test_other_intents():
    cases = {
        "what is the date": "date", "what day is it": "date",
        "start study mode": "study_on", "stop study mode": "study_off",
        "tell me a joke": "joke", "tell me a fact": "fact",
        "open hand commands": "help", "help": "help", "close help": "close_help",
        "what are my reminders": "list_reminders", "goodbye": "goodbye",
        "who are you": "about", "banana spaceship": "unknown",
        "remind me to stretch": "reminder_needs_time",
    }
    for text, expected in cases.items():
        got = parse_command(text, NOW).name
        assert got == expected, f"'{text}' -> {got}, expected {expected}"


# ---------------- Scheduler ----------------
def test_scheduler():
    s = Scheduler()
    s.add(NOW + dt.timedelta(minutes=5), "a", "reminder")
    s.add(NOW + dt.timedelta(minutes=1), "t", "timer")
    assert s.timer_seconds_left(NOW) == 60
    assert s.pop_due(NOW) == []
    due = s.pop_due(NOW + dt.timedelta(minutes=2))
    assert [d.message for d in due] == ["t"]
    assert s.timer_seconds_left(NOW) is None


# ---------------- Wake word flow ----------------
def test_wake_and_command_in_one_sentence():
    j, sp, _, ev = make_jello()
    j.on_transcript("jello what time is it", NOW)
    assert sp.said == ["It's 9:00 PM."], sp.said


def test_wake_then_command():
    j, sp, _, ev = make_jello()
    j.on_transcript("jello", NOW)
    assert sp.said == ["Yes?"]
    j.on_transcript("tell me a joke", NOW + dt.timedelta(seconds=2))
    assert len(sp.said) == 2


def test_ignores_speech_without_wake_word():
    j, sp, _, ev = make_jello()
    j.on_transcript("what time is it", NOW)
    assert sp.said == []


def test_command_window_times_out():
    j, sp, _, ev = make_jello()
    j.on_transcript("jello", NOW)
    j.tick(NOW + dt.timedelta(seconds=7))
    j.on_transcript("what time is it", NOW + dt.timedelta(seconds=8))
    assert sp.said == ["Yes?"], sp.said


def test_reminder_fires():
    j, sp, sched, ev = make_jello()
    j.on_transcript("jello remind me to stretch in one minute", NOW)
    j.tick(NOW + dt.timedelta(seconds=30))
    assert not any("Reminder" in s for s in sp.said)
    j.tick(NOW + dt.timedelta(seconds=61))
    assert "Hey! Reminder: stretch." in sp.said, sp.said


def test_study_and_help_requests():
    j, sp, _, ev = make_jello()
    j.on_transcript("jello start study mode", NOW)
    j.on_transcript("jello open hand commands", NOW)
    assert ("jello.study", {"on": True}) in ev
    assert ("jello.help", {"show": True}) in ev


# ---------------- Gestures ----------------
def test_gesture_hold():
    g = GestureHold({1, 2, 3, 5}, hold_s=1.0, cooldown_s=2.5)
    assert g.update(2, 0.0) is None
    assert g.update(2, 0.5) is None            # Not held long enough
    assert g.update(2, 1.1) == 2               # Fires
    assert g.update(2, 2.0) is None            # Doesn't fire again while held
    assert g.update(4, 2.1) is None            # 4 isn't a command
    assert g.update(None, 3.0) is None
    assert g.update(1, 3.1) is None
    assert g.update(1, 4.2) == 1               # Held 1.1 s, cooldown passed


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
