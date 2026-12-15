"""Countdown timers. Saved with their end time, so they survive a restart."""
import time
import uuid

from PySide6.QtCore import QObject, QTimer, Signal

KEY = "timers"
MAX = 24 * 3600


def clock(seconds):
    s = max(0, int(round(seconds)))
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def add(db, seconds, label="", now=None):
    if not 1 <= seconds <= MAX:
        raise ValueError("A timer must be between 1 second and 24 hours")
    t = {"id": uuid.uuid4().hex[:8], "label": " ".join(label.split())[:40] or f"{clock(seconds)} timer",
         "end": (now or time.time()) + seconds, "length": seconds}
    db.set(KEY, db.get(KEY, []) + [t])
    return t


def cancel(db, timer_id):
    db.set(KEY, [t for t in db.get(KEY, []) if t["id"] != timer_id])


def active(db):
    return sorted(db.get(KEY, []), key=lambda t: t["end"])


def pop_due(db, now=None):
    """Timers that have finished, removed from the list."""
    now = now or time.time()
    items = db.get(KEY, [])
    due = [t for t in items if t["end"] <= now]
    if due:
        db.set(KEY, [t for t in items if t["end"] > now])
    return due


class Service(QObject):
    done = Signal(dict)

    def __init__(self, db):
        super().__init__()
        self.db = db
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(1000)

    def check(self):
        for t in pop_due(self.db):
            self.done.emit(t)


_services = {}


def service(db):
    """One ticking service per database."""
    if id(db) not in _services:
        _services[id(db)] = Service(db)
    return _services[id(db)]
