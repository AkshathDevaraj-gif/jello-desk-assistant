"""
jello.py - Jello's brain and personality.

Jello receives three kinds of input:
    on_partial(text)    words heard so far (used to react FAST to "jello")
    on_transcript(text) a finished sentence from the speech recognizer
    on_gesture(count)   a held hand gesture (1, 2, 3 or 5 fingers)

...and reacts with:
    speech        (through the Speaker)
    a face        (event "face" -> OLED expression)
    status text   (event "status" -> OLED bottom line)
    requests      (events "jello.study", "jello.help", "jello.quit" for the main app)

Jello never touches the camera, the microphone or the Arduino directly.
That's why this file can be tested with fake inputs.
"""

import datetime as dt
import random

from assistant.brain.commands import parse_command

JOKES = [
    "Why did the robot go on vacation? It needed to recharge its batteries.",
    "Why are electricians always up to date? They're current.",
    "I would tell you a UDP joke, but you might not get it.",
    "Why did the resistor break up with the capacitor? Too much tension.",
    "What do you call a cat that knows Arduino? A purr-grammer.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
]

FACTS = [
    "The first computer bug was an actual moth, found in a Harvard computer in 1947.",
    "Your phone has more computing power than the computers that guided Apollo 11 to the Moon.",
    "Light travels about 30 centimeters in one nanosecond.",
    "The word robot comes from a Czech word meaning forced labor.",
    "A lightning bolt is about five times hotter than the surface of the Sun.",
    "Studying in focused 25-minute blocks is called the Pomodoro technique.",
]

# What each hand gesture does (finger count -> what Jello does)
GESTURE_ACTIONS = {
    1: ("time", "one finger: tell the time"),
    2: ("study_toggle", "two fingers: start or stop Study Mode"),
    3: ("focus_timer", "three fingers: start a 25 minute focus timer"),
    5: ("stop", "open hand: stop talking"),
}


def say_duration(seconds):
    """3725 -> 'one hour and two minutes' style text (numbers as digits for the voice)."""
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    parts = []
    if h:
        parts.append(f"{h} hour" + ("s" if h != 1 else ""))
    if m:
        parts.append(f"{m} minute" + ("s" if m != 1 else ""))
    if s and not h:
        parts.append(f"{s} second" + ("s" if s != 1 else ""))
    return " and ".join(parts) or "0 seconds"


def say_clock(when):
    """datetime -> '7:05 PM'"""
    return when.strftime("%I:%M %p").lstrip("0")


class Jello:
    def __init__(self, bus, speaker, scheduler, wake_words, command_window_s=6.0):
        self.bus = bus
        self.speaker = speaker
        self.scheduler = scheduler
        self.wake_words = [w.lower() for w in wake_words]
        self.command_window_s = command_window_s

        self.awaiting_until = None    # Heard "jello" alone: listen for a command until this time
        self.listening = False        # Showing the LISTEN face right now?
        self.study_on = False         # Kept in sync by the main app

    # ================= Output helpers =================
    def face(self, name):
        self.bus.publish("face", name=name)

    def status(self, text):
        self.bus.publish("status", text=text)

    def say(self, text, face="TALK", status=None):
        """Speak, show a face while talking, and print it to the terminal."""
        print(f"[jello] {text}")
        self.face(face)
        self.status(status or text[:20])
        self.speaker.say(text)

    # ================= Wake word handling =================
    def _find_wake(self, text):
        """Return the index where the command starts after the wake word, or -1."""
        words = text.lower().split()
        for i, w in enumerate(words):
            if w in self.wake_words:
                return i + 1, words
        return -1, words

    def on_partial(self, text, now):
        """React the moment 'jello' is heard, before the sentence is finished."""
        idx, _ = self._find_wake(text)
        if idx >= 0 and not self.listening:
            self.listening = True
            self.face("LISTEN")
            self.status("Listening...")

    def on_transcript(self, text, now):
        idx, words = self._find_wake(text)

        if idx >= 0:
            command = " ".join(words[idx:])
            if command:
                self.handle(command, now)                 # "jello what time is it"
            else:
                self.awaiting_until = now + dt.timedelta(seconds=self.command_window_s)
                self.listening = True
                self.face("LISTEN")
                self.say("Yes?", face="LISTEN", status="Listening...")
            return

        if self.awaiting_until and now <= self.awaiting_until:
            self.handle(text, now)                        # Command after a bare "jello"
            return

        # Not for Jello. If a partial result made us look up, relax again.
        if self.listening:
            self.listening = False
            self.face("NORMAL")
            self.status("Say 'Jello'")

    # ================= Commands =================
    def handle(self, text, now):
        self.awaiting_until = None
        self.listening = False
        self.face("THINK")
        intent = parse_command(text, now)
        print(f"[jello] heard: '{text}' -> {intent.name}")
        handler = getattr(self, f"_do_{intent.name}", self._do_unknown)
        handler(intent.args, now)

    def _do_time(self, args, now):
        self.say(f"It's {say_clock(now)}.")

    def _do_date(self, args, now):
        self.say(now.strftime("Today is %A, %B ") + str(now.day) + ".")

    def _do_timer(self, args, now):
        secs = args["seconds"]
        self.scheduler.cancel("timer")                    # One timer at a time keeps it simple
        self.scheduler.add(now + dt.timedelta(seconds=secs), "Timer done", "timer")
        self.say(f"Timer set for {say_duration(secs)}.", face="HAPPY")

    def _do_timer_needs_time(self, args, now):
        self.say("How long? Try: Jello, set a timer for ten minutes.", face="CONFUSED")

    def _do_timer_left(self, args, now):
        left = self.scheduler.timer_seconds_left(now)
        if left is None:
            self.say("There's no timer running.")
        else:
            self.say(f"{say_duration(left)} left.")

    def _do_cancel_timer(self, args, now):
        n = self.scheduler.cancel("timer")
        self.say("Timer cancelled." if n else "There's no timer running.")

    def _do_reminder(self, args, now):
        self.scheduler.add(args["due"], args["message"], "reminder")
        when = args["due"]
        delta = (when - now).total_seconds()
        if delta < 3600:
            self.say(f"Okay! I'll remind you to {args['message']} in {say_duration(delta)}.",
                     face="HAPPY")
        else:
            self.say(f"Okay! I'll remind you to {args['message']} at {say_clock(when)}.",
                     face="HAPPY")

    def _do_reminder_needs_time(self, args, now):
        self.say("When? Try: Jello, remind me to stretch in ten minutes.", face="CONFUSED")

    def _do_list_reminders(self, args, now):
        items = self.scheduler.upcoming("reminder")
        if not items:
            self.say("You have no reminders.")
            return
        parts = [f"{it.message} at {say_clock(it.due)}" for it in items[:3]]
        self.say(f"You have {len(items)} reminder{'s' if len(items) != 1 else ''}: "
                 + "; ".join(parts) + ".")

    def _do_study_on(self, args, now):
        self.bus.publish("jello.study", on=True)
        self.say("Study Mode on. I'll keep an eye out for your phone. You've got this!",
                 face="HAPPY", status="Study Mode")

    def _do_study_off(self, args, now):
        self.bus.publish("jello.study", on=False)
        self.say("Study Mode off. Nice work!", face="HAPPY", status="Break time")

    def _do_help(self, args, now):
        self.bus.publish("jello.help", show=True)
        self.say("Here's what I can do. Check the help screen. You can also hold up "
                 "one, two, three, or five fingers to control me.", face="HAPPY",
                 status="Help on screen")

    def _do_close_help(self, args, now):
        self.bus.publish("jello.help", show=False)
        self.say("Okay.", face="NORMAL")

    def _do_joke(self, args, now):
        self.say(random.choice(JOKES), face="HAPPY", status="Joke time")

    def _do_fact(self, args, now):
        self.say(random.choice(FACTS), face="TALK", status="Fun fact")

    def _do_about(self, args, now):
        self.say("I'm Jello, your desk assistant. Wobbly on the outside, focused on the inside.",
                 face="HAPPY")

    def _do_how_are_you(self, args, now):
        self.say("Feeling wobbly and wonderful. How's studying going?", face="HAPPY")

    def _do_hello(self, args, now):
        self.say("Hi there!", face="HAPPY")

    def _do_thanks(self, args, now):
        self.say("Anytime!", face="HAPPY")

    def _do_stop(self, args, now):
        self.speaker.stop()
        self.face("NORMAL")
        self.status("Say 'Jello'")

    def _do_goodbye(self, args, now):
        self.say("Goodbye! See you soon.", face="SLEEP", status="Goodbye")
        self.bus.publish("jello.quit")

    def _do_empty(self, args, now):
        self.face("NORMAL")

    def _do_unknown(self, args, now):
        self.say("Sorry, I don't know that one yet. Say: Jello, help.", face="CONFUSED")

    # ================= Gestures =================
    def on_gesture(self, count, now):
        action = GESTURE_ACTIONS.get(count, (None,))[0]
        print(f"[jello] gesture: {count} fingers -> {action}")
        if action == "time":
            self._do_time({}, now)
        elif action == "study_toggle":
            (self._do_study_off if self.study_on else self._do_study_on)({}, now)
        elif action == "focus_timer":
            self._do_timer({"seconds": 25 * 60}, now)
        elif action == "stop":
            self._do_stop({}, now)

    # ================= Called every frame by the main loop =================
    def tick(self, now):
        # Time-outs: "jello" said alone but no command followed
        if self.awaiting_until and now > self.awaiting_until:
            self.awaiting_until = None
            self.listening = False
            self.face("NORMAL")
            self.status("Say 'Jello'")

        # Due timers and reminders
        for item in self.scheduler.pop_due(now):
            if item.kind == "timer":
                self.say("Ding ding! Your timer is done.", face="HAPPY", status="Timer done!")
            else:
                self.say(f"Hey! Reminder: {item.message}.", face="HAPPY", status="Reminder!")

    def on_phone_warning(self, now):
        self.say(random.choice([
            "Hey! Phone down. You've got this.",
            "I see that phone! Back to studying.",
            "Eyes on the work, not the phone!",
        ]), face="ANGRY", status="PHONE!")

    def on_speech_finished(self):
        """Main loop calls this when the voice stops, to relax the face."""
        if not self.listening:
            self.face("NORMAL")
            self.status("Study Mode" if self.study_on else "Say 'Jello'")
