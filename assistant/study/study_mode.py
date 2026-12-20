"""
study_mode.py - decides WHEN to warn you. No camera or AI code in here.

The detector only answers "is there a phone in THIS frame?". That answer
flickers: one frame might miss your phone, another might mistake a
remote for one. This class turns the flickering yes/no into a calm,
reliable warning:

    - Warn only after the phone is seen TRIGGER_FRAMES frames IN A ROW
      (one false detection can't set it off)
    - End the warning only after CLEAR_FRAMES frames with NO phone
      (one missed frame can't cancel it)
    - After a warning ends, wait REWARN_COOLDOWN_S before another one
      (no rapid on/off/on spam)

Using two different thresholds for "start" and "stop" is called hysteresis.

Because this file has no camera code, it can be tested with fake data
(see tests/test_study_mode.py). That's a big reason to keep logic
separate from hardware.
"""


class StudyMonitor:
    def __init__(self, bus, trigger_frames=8, clear_frames=20, rewarn_cooldown_s=5.0):
        self.bus = bus
        self.trigger_frames = trigger_frames
        self.clear_frames = clear_frames
        self.rewarn_cooldown_s = rewarn_cooldown_s

        self.active = True             # Study Mode on? (False = Home mode)
        self.seen_streak = 0           # Frames in a row WITH a phone
        self.clear_streak = 0          # Frames in a row WITHOUT a phone
        self.warning = False           # Is a warning showing right now?
        self.warning_count = 0         # Warnings this session
        self.last_warning_end = -1e9   # Time the last warning ended
        self.session_start = None      # When Study Mode started
        self._last_timer_text = None

    # ---------- Mode switching ----------
    def set_active(self, active, now):
        self.active = active
        self.seen_streak = self.clear_streak = 0
        if self.warning:                         # Leaving Study Mode cancels any warning
            self.warning = False
            self.bus.publish("study.warning_ended")
        self.session_start = now if active else None
        self._last_timer_text = None
        self.bus.publish("mode.changed", mode="STUDY" if active else "HOME")

    # ---------- Called once per camera frame ----------
    def update(self, phone_seen, now):
        if not self.active:
            return

        if self.session_start is None:
            self.session_start = now

        # Count streaks: each one resets when the other kind of frame shows up
        if phone_seen:
            self.seen_streak += 1
            self.clear_streak = 0
        else:
            self.clear_streak += 1
            self.seen_streak = 0

        # Start a warning
        if (not self.warning
                and self.seen_streak >= self.trigger_frames
                and now - self.last_warning_end >= self.rewarn_cooldown_s):
            self.warning = True
            self.warning_count += 1
            self.bus.publish("study.warning_started", count=self.warning_count)

        # End a warning
        elif self.warning and self.clear_streak >= self.clear_frames:
            self.warning = False
            self.last_warning_end = now
            self.bus.publish("study.warning_ended")

        # Session timer: publish only when the displayed text changes (once per second)
        text = self.timer_text(now)
        if text != self._last_timer_text:
            self._last_timer_text = text
            self.bus.publish("study.timer", text=text)

    # ---------- Helpers for the screen ----------
    def timer_text(self, now):
        if self.session_start is None:
            return "00:00"
        secs = int(now - self.session_start)
        return f"{secs // 60:02d}:{secs % 60:02d}"

    def trigger_progress(self):
        """0.0 - 1.0: how close the current streak is to triggering a warning."""
        return min(1.0, self.seen_streak / self.trigger_frames)
