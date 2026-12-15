"""The notch's own widgets: clock and timers."""
import time
from datetime import datetime

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ...core import timers, ui
from ...core.tiles import Ring, Tile, hrow, ibtn, set_ibtn, text

STEPS = [1, 2, 3, 5, 10, 15, 20, 25, 30, 45, 60, 90, 120]


class ClockTile(Tile):
    heading = "Time"
    icon = "@clock"

    def build(self):
        self.big = text("", 32, bold=True)
        self.small = text("", 12, ui.MUTED)
        self.lay.addWidget(self.big)
        self.lay.addWidget(self.small)

    def refresh(self):
        now = datetime.now()
        self.big.setText(f"{now:%H:%M}<span style='font-size:15px;color:{ui.MUTED}'> :{now:%S}</span>")
        self.small.setText(f"{now:%A} {now.day} {now:%B}")


class TimersTile(Tile):
    """A ring that empties as the timer runs. Pick a length with − and +."""
    heading = "Timer"
    icon = "@timer"

    def build(self):
        saved = self.db.get("notch_timer_minutes", 10)
        self.step = STEPS.index(saved) if saved in STEPS else 4
        self.ring = Ring(56)
        self.status = text("", 12, ui.MUTED)
        self.length = QLabel()
        self.length.setStyleSheet("font-size:13px;font-weight:600;padding:0 4px;")
        self.minus = ibtn("@minus", lambda: self.nudge(-1), "Shorter")
        self.plus = ibtn("@add", lambda: self.nudge(1), "Longer")
        self.go = ibtn("@play", self.start_or_cancel, "Start", main=True)
        right = QWidget()
        col = QVBoxLayout(right)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        col.addWidget(self.status)
        col.addWidget(hrow(self.minus, self.length, self.plus, None, self.go, spacing=4))
        self.lay.addWidget(hrow(self.ring, right, spacing=12))

    def refresh(self):
        items = timers.active(self.db)
        mins = STEPS[self.step]
        self.length.setText(f"{mins} min")
        if items:
            t = items[0]
            left = t["end"] - time.time()
            self.ring.set(left / max(1, t.get("length", left)), timers.clock(left))
            more = f"  +{len(items) - 1} more" if len(items) > 1 else ""
            self.status.setText(f"{t['label']}{more}")
            set_ibtn(self.go, "@close", "Cancel this timer")
        else:
            self.ring.set(1.0, f"{mins}:00" if mins < 60 else f"{mins // 60}h{mins % 60 or ''}")
            self.status.setText("Ready")
            set_ibtn(self.go, "@play", "Start")

    def nudge(self, d):
        self.step = max(0, min(len(STEPS) - 1, self.step + d))
        self.db.set("notch_timer_minutes", STEPS[self.step])
        self.refresh()

    def start_or_cancel(self):
        items = timers.active(self.db)
        if items:
            timers.cancel(self.db, items[0]["id"])
        else:
            timers.add(self.db, STEPS[self.step] * 60)
        self.refresh()

    def start(self):
        timers.add(self.db, STEPS[self.step] * 60)
        self.refresh()

    def cancel(self):
        items = timers.active(self.db)
        if items:
            timers.cancel(self.db, items[0]["id"])
        self.refresh()


WIDGETS = [
    {"id": "clock", "title": "Clock and date", "icon": "@clock", "make": ClockTile},
    {"id": "timers", "title": "Timer", "icon": "@timer", "make": TimersTile},
]
