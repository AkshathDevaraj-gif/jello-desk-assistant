"""
scheduler.py - keeps track of timers and reminders, and tells Jello when one is due.

Times are stored as datetimes, so "at 7:30 pm" and "in 10 minutes" work the same way.
No threads: Jello's main loop calls pop_due(now) many times per second.
"""

import datetime as dt
from dataclasses import dataclass


@dataclass
class ScheduledItem:
    due: dt.datetime
    message: str
    kind: str            # "timer" or "reminder"


class Scheduler:
    def __init__(self):
        self.items = []

    def add(self, due, message, kind):
        self.items.append(ScheduledItem(due, message, kind))
        self.items.sort(key=lambda it: it.due)       # Soonest first

    def pop_due(self, now):
        """Remove and return every item whose time has come."""
        due = [it for it in self.items if it.due <= now]
        self.items = [it for it in self.items if it.due > now]
        return due

    def cancel(self, kind):
        before = len(self.items)
        self.items = [it for it in self.items if it.kind != kind]
        return before - len(self.items)              # How many were cancelled

    def upcoming(self, kind):
        return [it for it in self.items if it.kind == kind]

    def timer_seconds_left(self, now):
        """Seconds left on the soonest timer, or None if no timer is running."""
        timers = self.upcoming("timer")
        if not timers:
            return None
        return max(0, int((timers[0].due - now).total_seconds()))
