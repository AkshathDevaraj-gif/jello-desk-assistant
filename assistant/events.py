"""
events.py - a tiny "event bus" that lets modules talk without knowing about each other.

How it works:
    bus.subscribe("study.warning_started", some_function)   # "tell me when this happens"
    bus.publish("study.warning_started", count=3)          # "this just happened"

Why this matters for the whole assistant:
    The phone detector doesn't know the Arduino exists. The Arduino link
    doesn't know where warnings come from. Later, the voice module, the
    gesture module and the on-screen overlay will just subscribe to the
    events they care about. You can add or remove a module without
    editing the others - that's what makes the project modular.

Event names used so far:
    "mode.changed"            mode="STUDY" or "HOME"
    "study.warning_started"   count=<total warnings this session>
    "study.warning_ended"
    "study.timer"             text="12:34"
    "status"                  text="Watching..."
"""

from collections import defaultdict


class EventBus:
    def __init__(self):
        # event name -> list of functions to call
        self._handlers = defaultdict(list)

    def subscribe(self, event_name, handler):
        """Call `handler(**data)` every time `event_name` is published."""
        self._handlers[event_name].append(handler)

    def publish(self, event_name, **data):
        """Announce that something happened. Every subscriber gets called."""
        for handler in self._handlers[event_name]:
            try:
                handler(**data)
            except Exception as err:          # One broken module must not crash the rest
                print(f"[events] handler for '{event_name}' failed: {err}")
