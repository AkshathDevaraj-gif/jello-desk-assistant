"""
commands.py - turns what you said (text) into an Intent (what you want).

    "remind me to drink water in ten minutes"
        -> Intent("reminder", message="drink water", due=<time in 10 min>)

This file is pure Python: no microphone, no camera. That means every
command can be tested by typing text (see tests/test_commands.py).

The speech recognizer writes numbers as words ("twenty five"), so this
file also converts number words into real numbers.
"""

import datetime as dt
from dataclasses import dataclass, field


@dataclass
class Intent:
    name: str                       # e.g. "time", "timer", "reminder", "unknown"
    args: dict = field(default_factory=dict)


# ---------------- Number words -> numbers ----------------
ONES = {"zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
        "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
        "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
        "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


def read_number(tokens, i):
    """
    Read a number starting at tokens[i].
    Returns (value, how_many_tokens_used), or (None, 0) if there's no number there.
        ["twenty", "five", ...] -> (25, 2)     ["10", ...] -> (10, 1)     ["a", ...] -> (1, 1)
    """
    if i >= len(tokens):
        return None, 0
    t = tokens[i]
    if t.isdigit():
        return int(t), 1
    if t in ("a", "an"):
        return 1, 1
    if t in TENS:
        value = TENS[t]
        if i + 1 < len(tokens) and tokens[i + 1] in ONES and 0 < ONES[tokens[i + 1]] < 10:
            return value + ONES[tokens[i + 1]], 2
        return value, 1
    if t in ONES:
        return ONES[t], 1
    return None, 0


UNIT_SECONDS = {"second": 1, "seconds": 1, "minute": 60, "minutes": 60,
                "hour": 3600, "hours": 3600}


def find_duration(tokens):
    """
    Find a duration like "ten minutes" or "half an hour".
    Returns (seconds, start_index, end_index) or (None, -1, -1).
    """
    for i in range(len(tokens)):
        # "half an hour"
        if tokens[i:i + 3] == ["half", "an", "hour"]:
            return 1800, i, i + 3
        value, used = read_number(tokens, i)
        if value is not None and i + used < len(tokens) and tokens[i + used] in UNIT_SECONDS:
            return value * UNIT_SECONDS[tokens[i + used]], i, i + used + 1
    return None, -1, -1


def find_clock_time(tokens, now):
    """
    Find "at seven", "at seven thirty pm", "at 7 15 a m" after the word "at".
    Returns (datetime, start_index, end_index) or (None, -1, -1).
    If you don't say am/pm, Jello picks the next time that hour comes around.
    """
    for i, t in enumerate(tokens):
        if t != "at":
            continue
        hour, used = read_number(tokens, i + 1)
        if hour is None or not 0 <= hour <= 23:
            continue
        j = i + 1 + used
        minute = 0
        if j < len(tokens) and tokens[j] in ("o'clock", "oclock"):
            j += 1
        else:
            m, used_m = read_number(tokens, j)
            if m is not None and 0 <= m <= 59 and tokens[j] not in ("a", "an"):
                minute, j = m, j + used_m

        # am / pm can come out as "pm" or "p m"
        period = None
        if j < len(tokens) and tokens[j] in ("am", "pm"):
            period, j = tokens[j], j + 1
        elif j + 1 < len(tokens) and tokens[j] in ("a", "p") and tokens[j + 1] == "m":
            period, j = tokens[j] + "m", j + 2

        candidates = []
        if period == "am":
            candidates = [hour % 12]
        elif period == "pm":
            candidates = [hour % 12 + 12]
        elif hour > 12:
            candidates = [hour]
        else:
            candidates = [hour % 12, hour % 12 + 12]     # Could be morning or evening

        best = None
        for h in candidates:
            when = now.replace(hour=h, minute=minute, second=0, microsecond=0)
            if when <= now:
                when += dt.timedelta(days=1)
            if best is None or when < best:
                best = when
        return best, i, j
    return None, -1, -1


def _has(tokens, *words):
    return any(w in tokens for w in words)


def _has_phrase(text, *phrases):
    return any(p in text for p in phrases)


# ---------------- Text -> Intent ----------------
def parse_command(text, now=None):
    """Main entry point. `now` is a datetime (passed in so tests can control time)."""
    now = now or dt.datetime.now()
    text = text.lower().strip()
    tokens = text.replace("'s", " is").split()

    if not tokens:
        return Intent("empty")

    # Help / how to use (including "open hand commands" / gestures)
    if _has_phrase(text, "close help", "hide help", "close the help"):
        return Intent("close_help")
    if _has_phrase(text, "help", "what can you do", "how do i use", "hand command",
                   "gesture", "instructions", "commands"):
        return Intent("help")

    # Reminders
    if "remind" in tokens:
        return _parse_reminder(tokens, now)
    if _has_phrase(text, "my reminders", "any reminders", "list reminders"):
        return Intent("list_reminders")

    # Timers ("timer" must be checked BEFORE "time")
    if _has(tokens, "timer", "timers"):
        if _has(tokens, "cancel", "stop", "delete", "clear"):
            return Intent("cancel_timer")
        if _has_phrase(text, "how long", "how much time", "left"):
            return Intent("timer_left")
        seconds, _, _ = find_duration(tokens)
        if seconds:
            return Intent("timer", {"seconds": seconds})
        return Intent("timer_needs_time")

    # Study mode
    if _has(tokens, "study", "studying", "focus"):
        if _has(tokens, "stop", "end", "exit", "off", "done", "finish"):
            return Intent("study_off")
        return Intent("study_on")
    if _has_phrase(text, "home mode", "relax mode", "break time"):
        return Intent("study_off")

    # Clock and calendar
    if "time" in tokens:
        return Intent("time")
    if _has(tokens, "date", "day", "today"):
        return Intent("date")

    # Fun
    if _has(tokens, "joke", "funny", "laugh"):
        return Intent("joke")
    if _has(tokens, "fact", "facts") or _has_phrase(text, "tell me something", "teach me"):
        return Intent("fact")

    # Personality
    if _has_phrase(text, "who are you", "your name", "what are you"):
        return Intent("about")
    if _has_phrase(text, "how are you", "how is it going"):
        return Intent("how_are_you")
    if _has(tokens, "hello", "hi", "hey"):
        return Intent("hello")
    if _has(tokens, "thanks", "thank"):
        return Intent("thanks")

    # Control
    if _has(tokens, "goodbye", "bye") or _has_phrase(text, "shut down", "turn off"):
        return Intent("goodbye")
    if _has(tokens, "stop", "quiet", "nevermind", "never", "cancel", "shush"):
        return Intent("stop")

    return Intent("unknown", {"text": text})


def _parse_reminder(tokens, now):
    """
    "remind me to drink water in ten minutes"
    "remind me in five minutes to stretch"
    "remind me at seven thirty pm to call mom"
    """
    # Everything after "remind me"
    start = tokens.index("remind") + 1
    if start < len(tokens) and tokens[start] == "me":
        start += 1
    words = tokens[start:]

    due = None
    seconds, s, e = find_duration(words)
    if seconds:
        due = now + dt.timedelta(seconds=seconds)
        if s > 0 and words[s - 1] == "in":       # Also remove the word "in"
            s -= 1
        words = words[:s] + words[e:]
    else:
        when, s, e = find_clock_time(words, now)
        if when:
            due = when
            words = words[:s] + words[e:]

    if due is None:
        return Intent("reminder_needs_time")

    # Tidy up the message: drop a leading "to"/"that"
    while words and words[0] in ("to", "that", "about"):
        words = words[1:]
    message = " ".join(words) or "your reminder"
    return Intent("reminder", {"message": message, "due": due})
