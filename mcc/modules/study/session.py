"""Study session: start a timer, study, finish, and the hours are counted."""
import time
from datetime import date, datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDateTimeEdit, QDialog, QFormLayout, QHeaderView, QListWidget, QSpinBox, QListWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ...core import profile, ui
from . import logic

KEY = "open_session"
GAP = 90            # a longer jump between ticks means the PC slept, so it is not counted
SAVE_EVERY = 15     # seconds between safety saves


class Stopwatch:
    """Counts study time and keeps it in the database, so closing the app,
    a crash or a shutdown never loses a session. It comes back paused."""

    def __init__(self, db, clock=time.monotonic):
        self.db, self.clock = db, clock
        saved = db.get(KEY)
        self.active = saved is not None
        self.subject = saved["subject"] if saved else ""
        self.seconds = saved["seconds"] if saved else 0.0
        self.running = False
        self.last = self.saved_at = clock()

    def _save(self):
        self.db.set(KEY, {"subject": self.subject, "seconds": self.seconds})
        self.saved_at = self.clock()

    def start(self, subject):
        self.active, self.running, self.subject, self.seconds = True, True, subject, 0.0
        self.last = self.clock()
        self._save()

    def tick(self):
        now = self.clock()
        if self.running:
            if now - self.last <= GAP:
                self.seconds += now - self.last
            if now - self.saved_at >= SAVE_EVERY:
                self._save()
        self.last = now

    def pause(self):
        self.tick()
        self.running = False
        self._save()

    def resume(self):
        self.last = self.clock()
        self.running = True

    def clear(self):
        self.active = self.running = False
        self.seconds = 0.0
        self.db.unset(KEY)

    def finish(self):
        """Saves the session and returns its minutes (0 if under a minute)."""
        self.tick()
        minutes = round(self.seconds / 60, 1) if self.seconds >= 60 else 0
        if minutes:
            logic.log_session(self.db, self.subject, minutes)
        self.clear()
        return minutes


def hm(minutes):
    h, m = divmod(round(minutes), 60)
    return f"{h}h {m}m" if h else f"{m}m"


class EditDialog(QDialog):
    """Change a saved session's subject, finish time and length."""

    def __init__(self, parent, row):
        super().__init__(parent)
        self.db, self.row = parent.db, row
        self.setWindowTitle("Edit session")
        self.setMinimumWidth(420)
        form = QFormLayout(self)
        form.setSpacing(12)
        self.subject = QComboBox()
        subjects = profile.subjects(self.db)
        self.subject.addItems(subjects + ([row["subject"]] if row["subject"] not in subjects else []))
        self.subject.setCurrentText(row["subject"])
        self.finished = QDateTimeEdit(datetime.fromisoformat(row["at"]))
        self.finished.setCalendarPopup(True)
        self.finished.setDisplayFormat("ddd d MMM yyyy, HH:mm")
        total = round(row["minutes"])
        self.hours, self.minutes = QSpinBox(), QSpinBox()
        self.hours.setRange(0, 24)
        self.hours.setSuffix(" h")
        self.minutes.setRange(0, 59)
        self.minutes.setSuffix(" min")
        self.hours.setValue(total // 60)
        self.minutes.setValue(total % 60)
        for w in (self.hours, self.minutes):
            w.setMinimumSize(110, 40)
        self.msg = ui.label("", 15, ui.WARN)
        form.addRow("Subject", self.subject)
        form.addRow("Finished at", self.finished)
        form.addRow("Time studied", ui.row(self.hours, self.minutes))
        form.addRow(self.msg)
        form.addRow(ui.row(None, ui.button("Cancel", self.reject), ui.button("Save", self.save, "primary")))

    def save(self):
        # Unchanged fields keep their exact saved values (the screen rounds them).
        minutes = self.hours.value() * 60 + self.minutes.value()
        if minutes == round(self.row["minutes"]):
            minutes = self.row["minutes"]
        old = datetime.fromisoformat(self.row["at"])
        finished = self.finished.dateTime().toPython().replace(second=0, microsecond=0)
        if finished == old.replace(second=0, microsecond=0):
            finished = old
        try:
            logic.edit_session(self.db, self.row["id"], self.subject.currentText(), finished, minutes)
        except ValueError as e:
            self.msg.setText(str(e) + ".")
            return
        self.accept()


class SessionTab(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.db = page, page.db
        self.watch = Stopwatch(self.db)
        l = QVBoxLayout(self)
        self.clock = ui.label("00:00:00", 72, bold=True)
        self.state = ui.label("", 18, ui.MUTED)
        for w in (self.clock, self.state):
            w.setAlignment(Qt.AlignCenter)
        self.subject = QComboBox()
        self.subject.addItems(profile.subjects(self.db))
        self.subject.setCurrentText(self.db.get("session_subject", profile.first_subject(self.db)))
        self.start_b = ui.button("▶  Start studying", self.start, "big")
        self.pause_b = ui.button("Pause", self.pause)
        self.finish_b = ui.button("■  Finish and save", self.finish, "big")
        self.cancel_b = ui.button("Discard", self.discard)
        self.msg = ui.label("", 16, ui.GOOD)
        self.msg.setAlignment(Qt.AlignCenter)
        l.addWidget(ui.card(
            self.clock, self.state, ui.row(None, ui.label("Subject", wrap=False), self.subject, None),
            ui.row(None, self.start_b, self.finish_b, self.pause_b, self.cancel_b, None), self.msg))

        self.totals = {}
        cards = []
        for key in ("Today", "This week", "All time"):
            n = self.totals[key] = ui.label("", 30, bold=True)
            cards.append(ui.card(ui.muted(key), n))
        l.addWidget(ui.row(*cards, stretch=False))
        self.days = QTreeWidget()
        self.days.setHeaderLabels(["Day", "Studied"])
        self.days.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.days.setColumnWidth(1, 140)
        self.days.setMinimumHeight(260)
        self.no_days = ui.muted("Nothing saved yet. Your first session will show here.")
        l.addWidget(ui.card(self.days, self.no_days, ui.muted("Click a day to see each subject."), heading="Day by day"))
        self.by_subject = ui.label("", 16, wrap=False)
        l.addWidget(ui.card(self.by_subject, heading="Hours by subject"))
        self.chart = ui.BarChart()
        l.addWidget(ui.card(self.chart, heading="Hours per week"))
        self.list = QListWidget()
        self.list.setMinimumHeight(200)
        self.list.itemDoubleClicked.connect(lambda *_: self.edit())
        l.addWidget(ui.card(self.list, ui.row(ui.button("Edit selected", self.edit, "primary"), ui.button("Delete selected", self.delete)),
                            ui.muted("Tip: double-click a session to edit it."), heading="Saved sessions"))
        l.addStretch()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.draw()
        self.load()

    def start(self):
        if self.page.pomo.mode == "focus":
            self.msg.setText("A Pomodoro is running. Stop it first, so the time is not counted twice.")
            return
        self.db.set("session_subject", self.subject.currentText())
        self.watch.start(self.subject.currentText())
        self.msg.setText("")
        self.draw()

    def pause(self):
        if self.watch.running:
            self.watch.pause()
        elif self.page.pomo.mode == "focus":
            self.msg.setText("A Pomodoro is running. Stop it first, so the time is not counted twice.")
        else:
            self.watch.resume()
        self.draw()

    def finish(self):
        subject, minutes = self.watch.subject, self.watch.finish()
        self.msg.setText(f"Saved: {hm(minutes)} of {subject}. Well done! 🎉" if minutes else "Under a minute, so it was not saved.")
        self.draw()
        self.load()

    def discard(self):
        self.watch.pause()
        self.draw()
        if ui.confirm(self, "Discard session", f"Throw away this {hm(self.watch.seconds / 60)} session without saving it?", "Discard"):
            self.watch.clear()
            self.msg.setText("Session discarded.")
        self.draw()

    def tick(self):
        self.watch.tick()
        if self.watch.active:
            self.draw()

    def draw(self):
        w, s = self.watch, int(self.watch.seconds)
        self.clock.setText(f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}")
        self.state.setText(f"Studying {w.subject}" if w.running else f"Paused: {w.subject}" if w.active else "Ready when you are")
        self.start_b.setVisible(not w.active)
        self.subject.setEnabled(not w.active)
        for b in (self.pause_b, self.finish_b, self.cancel_b):
            b.setVisible(w.active)
        self.pause_b.setText("Pause" if w.running else "Resume")

    def load(self):
        t = logic.totals(self.db)
        for key, n in zip(("Today", "This week", "All time"), t):
            self.totals[key].setText(hm(n))
        self.days.clear()
        today = date.today()
        for day, total, subjects in logic.daily_totals(self.db):
            name = "Today" if day == today else "Yesterday" if (today - day).days == 1 else f"{day:%a} {day.day} {day:%b %Y}"
            top = QTreeWidgetItem(self.days, [name, hm(total)])
            for subject, m in subjects:
                QTreeWidgetItem(top, [subject, hm(m)])
        self.no_days.setVisible(self.days.topLevelItemCount() == 0)
        rows = logic.minutes_by_subject(self.db, date(2000, 1, 1))
        self.by_subject.setText("\n".join(f"{r['subject']}: {hm(r['m'])}" for r in rows) or "Nothing saved yet.")
        self.chart.set_data(logic.weekly_hours(self.db), "hours")
        self.list.clear()
        for r in self.db.query("SELECT * FROM study_sessions ORDER BY at DESC, id DESC LIMIT 200"):
            it = QListWidgetItem(f"{datetime.fromisoformat(r['at']):%a %d %b %Y, %H:%M}    {r['subject']}    {hm(r['minutes'])}")
            it.setData(Qt.UserRole, r["id"])
            self.list.addItem(it)

    def edit(self):
        it = self.list.currentItem()
        if not it:
            self.msg.setText("Click a saved session first, then Edit.")
            return
        row = self.db.one("SELECT * FROM study_sessions WHERE id=?", (it.data(Qt.UserRole),))
        if row and EditDialog(self, row).exec():
            self.msg.setText("Session updated.")
            self.load()

    def delete(self):
        it = self.list.currentItem()
        if it and ui.confirm(self, "Delete session", f"Delete this session?\n{it.text()}", "Delete"):
            logic.delete_session(self.db, it.data(Qt.UserRole))
            self.load()

    def shutdown(self):
        if self.watch.active:
            self.watch.pause()
