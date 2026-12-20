"""
Tests for the Study Mode rules, using fake "phone seen / not seen" frames.
No camera or AI needed. Run from the desk_assistant folder:

    python -m tests.test_study_mode
"""

from assistant.events import EventBus
from assistant.study.study_mode import StudyMonitor


def make():
    bus = EventBus()
    log = []
    bus.subscribe("study.warning_started", lambda count: log.append(("start", count)))
    bus.subscribe("study.warning_ended", lambda: log.append(("end",)))
    m = StudyMonitor(bus, trigger_frames=8, clear_frames=20, rewarn_cooldown_s=5.0)
    return m, log


def feed(m, pattern, t0, fps=25):
    """Feed a list of True/False frames, one every 1/fps seconds. Returns the end time."""
    t = t0
    for seen in pattern:
        m.update(seen, t)
        t += 1 / fps
    return t


def test_needs_frames_in_a_row():
    m, log = make()
    t = feed(m, [True] * 7 + [False] + [True] * 7, 0)        # Never 8 in a row
    assert log == [], log
    feed(m, [True], t)                                         # 8th in a row -> warn
    assert log == [("start", 1)], log


def test_one_missed_frame_does_not_cancel():
    m, log = make()
    t = feed(m, [True] * 8, 0)
    t = feed(m, [False] * 5 + [True] + [False] * 19, t)       # Gap of 19 < 20
    assert log == [("start", 1)], log
    feed(m, [False], t)                                        # 20 clear frames -> end
    assert log == [("start", 1), ("end",)], log


def test_cooldown_blocks_instant_rewarn():
    m, log = make()
    t = feed(m, [True] * 8 + [False] * 20, 0)                 # Warn, then clear
    t = feed(m, [True] * 10, t)                                # Too soon after the end
    assert log == [("start", 1), ("end",)], log
    feed(m, [True] * 200, t)                                   # Keeps seeing it past the cooldown
    assert log[-1] == ("start", 2), log


def test_home_mode_ignores_phones():
    m, log = make()
    m.set_active(False, 0)
    feed(m, [True] * 50, 0)
    assert log == [], log


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
