import time
from datetime import date, timedelta

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QGridLayout, QInputDialog, QLineEdit,
    QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from ...core import profile, ui
from . import logic
from .countdown import CountdownTab
from .session import SessionTab


def combo(items):
    c = QComboBox()
    c.addItems(items)
    return c


class Pomodoro(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.db = page, page.db
        self.mode, self.ends, self.left, self.total = "idle", 0, 0, 0
        l = QVBoxLayout(self)
        self.clock = ui.label("25:00", 72, bold=True)
        self.clock.setAlignment(Qt.AlignCenter)
        self.state = ui.label("Ready to focus", 18, ui.MUTED)
        self.state.setAlignment(Qt.AlignCenter)
        self.progress = ui.bar()
        self.subject = combo(profile.subjects(self.db))
        self.subject.setCurrentText(self.db.get("pomo_subject", profile.first_subject(self.db)))
        self.focus, self.rest = QSpinBox(), QSpinBox()
        for box, key, default, top in ((self.focus, "pomo_focus", 25, 600), (self.rest, "pomo_break", 5, 240)):
            box.setRange(1, top)
            box.setValue(self.db.get(key, default))
            box.setSuffix(" min")
            box.setMinimumSize(110, 38)
            box.valueChanged.connect(lambda v, k=key: (self.db.set(k, v), self.draw()))
        self.preset = QComboBox()
        for f, r in profile.POMODORO_PRESETS:
            self.preset.addItem(f"{f} min focus, {r} min break", (f, r))
        self.preset.addItem("Custom (type any length)", None)
        self.preset.activated.connect(self.use_preset)
        self.start_b = ui.button("Start focus", self.start_focus, "big")
        self.pause_b = ui.button("Pause", self.pause)
        self.stop_b = ui.button("Stop and log", self.stop)
        self.today = ui.muted()
        l.addWidget(ui.card(
            self.clock, self.state, self.progress,
            ui.row(None, self.start_b, self.pause_b, self.stop_b, None),
            ui.row(None, ui.label("Subject", wrap=False), self.subject, self.preset, None),
            ui.row(None, ui.label("Focus", wrap=False), self.focus,
                   ui.label("Break", wrap=False), self.rest, None)))
        l.addWidget(ui.card(self.today, heading="Last 7 days"))
        l.addStretch()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.draw()

    def _begin(self, mode, minutes):
        self.mode, self.total = mode, minutes * 60
        self.left, self.ends = self.total, time.monotonic() + self.total
        self.timer.start(250)
        self.draw()

    def use_preset(self, *_):
        pair = self.preset.currentData()
        if pair:
            self.focus.setValue(pair[0])
            self.rest.setValue(pair[1])
        else:
            self.focus.setFocus()
            self.focus.selectAll()

    def start_focus(self):
        if self.page.session.watch.running:
            self.state.setText("A study session is running. Finish or pause it first.")
            return
        self.db.set("pomo_subject", self.subject.currentText())
        self.session_subject = self.subject.currentText()
        self._begin("focus", self.focus.value())

    def pause(self):
        if self.mode == "idle":
            return
        if self.timer.isActive():
            self.timer.stop()
        else:
            self.ends = time.monotonic() + self.left
            self.timer.start(250)
        self.draw()

    def _log(self, seconds):
        minutes = round(seconds / 60, 1)
        if minutes >= 1:
            logic.log_session(self.db, self.session_subject, minutes)
        return minutes

    def stop(self):
        if self.mode == "focus":
            self._log(self.total - self.left)
        self.timer.stop()
        self.mode = "idle"
        self.draw()

    def tick(self):
        self.left = max(0, self.ends - time.monotonic())
        if self.left <= 0:
            if self.mode == "focus":
                self._log(self.total)
                self.db.set("pomodoros", self.db.get("pomodoros", 0) + 1)
                self.page.app.notify("Focus done", f"Take {self.rest.value()} minutes. Try the reaction game on Home.")
                QApplication.beep()
                self._begin("break", self.rest.value())
            else:
                self.page.app.notify("Break over", "Ready for another round?")
                QApplication.beep()
                self.stop()
            return
        self.draw()

    def draw(self):
        secs = round(self.left) if self.mode != "idle" else self.focus.value() * 60
        self.clock.setText(f"{secs // 60:02d}:{secs % 60:02d}")
        paused = self.mode != "idle" and not self.timer.isActive()
        names = {"idle": "Ready to focus", "focus": "Focus time", "break": "Break time"}
        self.state.setText("Paused" if paused else names[self.mode])
        self.progress.setValue(round(100 * (1 - self.left / self.total)) if self.mode != "idle" else 0)
        self.start_b.setVisible(self.mode == "idle")
        self.pause_b.setVisible(self.mode != "idle")
        self.stop_b.setVisible(self.mode != "idle")
        self.stop_b.setText("Stop and log" if self.mode == "focus" else "Skip break")
        self.pause_b.setText("Resume" if paused else "Pause")
        pair = (self.focus.value(), self.rest.value())
        self.preset.setCurrentIndex(profile.POMODORO_PRESETS.index(pair) if pair in profile.POMODORO_PRESETS else self.preset.count() - 1)
        if self.mode == "idle":
            rows = logic.minutes_by_subject(self.db, date.today() - timedelta(days=6))
            self.today.setText("\n".join(f"{r['subject']}: {int(r['m'] // 60)}h {int(r['m'] % 60)}m" for r in rows)
                               or "No study time logged yet.")


class Chapters(QWidget):
    def __init__(self, page):
        super().__init__()
        self.db = page.db
        l = QVBoxLayout(self)
        self.total = ui.label("", 18, bold=True)
        self.total_bar = ui.bar()
        self.book = QLineEdit(logic.book(self.db))
        self.book.setPlaceholderText("Your book, for example: Biology for Beginners")
        self.book.setMaxLength(80)
        self.how_many = QSpinBox()
        self.how_many.setRange(1, logic.MAX_CHAPTERS)
        self.how_many.setValue(logic.count(self.db))
        self.how_many.setSuffix(" chapters")
        self.how_many.setMinimumSize(140, 38)
        self.book_msg = ui.muted()
        l.addWidget(ui.card(self.total, self.total_bar,
                            ui.row(self.book, self.how_many, ui.button("Save", self.save_book, "primary")), self.book_msg,
                            ui.muted("Type a title beside its number, or paste your whole contents list at once."),
                            ui.row(ui.button("Paste chapter titles…", self.paste))))
        self.names = {}
        self.holder = QWidget()
        self.grid = QGridLayout(self.holder)
        self.grid.setHorizontalSpacing(14)
        self.grid.setColumnStretch(1, 1)
        l.addWidget(ui.card(self.holder))
        l.addStretch()
        self.draw()

    def save_book(self):
        try:
            logic.set_book(self.db, self.book.text(), self.how_many.value())
        except ValueError as e:
            self.book_msg.setText(str(e) + ".")
            return
        self.book_msg.setText("Saved.")
        self.draw()

    def draw(self):
        ui.clear(self.grid)
        self.names = {}
        g = self.grid
        for i, c in enumerate(self.db.query("SELECT * FROM chapters WHERE num<=? ORDER BY num", (logic.count(self.db),))):
            g.addWidget(ui.label(str(c["num"]), 16, bold=True, wrap=False), i, 0)
            name = self.names[c["num"]] = QLineEdit(c["title"])
            name.setPlaceholderText("Add title")
            name.editingFinished.connect(lambda e=name, n=c["num"]: self.db.execute(
                "UPDATE chapters SET title=? WHERE num=?", (e.text().strip(), n)))
            g.addWidget(name, i, 1)
            b = ui.bar(logic.chapter_percent(c))
            b.setFixedWidth(130)
            for j, s in enumerate(logic.STEPS):
                box = QCheckBox(s.capitalize())
                box.setChecked(bool(c[s]))
                box.toggled.connect(lambda on, n=c["num"], s=s, b=b: self.tick(n, s, on, b))
                g.addWidget(box, i, 2 + j)
            g.addWidget(b, i, 5)
        self.update_total()

    def paste(self):
        text, ok = QInputDialog.getMultiLineText(self, "Paste chapter titles", "One title per line, starting at chapter 1:")
        if ok:
            n = logic.paste_titles(self.db, text)
            for c in self.db.query("SELECT num, title FROM chapters"):
                if c["num"] in self.names:
                    self.names[c["num"]].setText(c["title"])
            ui.tell(self, "Chapter titles", f"{n} titles saved.")

    def tick(self, num, step, on, b):
        logic.set_step(self.db, num, step, on)
        b.setValue(logic.chapter_percent(self.db.one("SELECT * FROM chapters WHERE num=?", (num,))))
        self.update_total()

    def update_total(self):
        p = logic.overall_percent(self.db)
        name = logic.book(self.db)
        n = logic.count(self.db)
        self.total.setText(f"{name}: {p}% done (chapters 1 to {n})" if name else f"Chapters 1 to {n}: {p}% done")
        self.total_bar.setValue(p)


class StudyPage(ui.Page):
    heading = "Study Hub"

    def build(self):
        logic.setup(self.db)
        tabs = self.tabs = QTabWidget()
        self.pomo = Pomodoro(self)
        self.session, self.countdown = SessionTab(self), CountdownTab(self)
        for w, t in ((self.session, "Study session"), (self.pomo, "Pomodoro"), (Chapters(self), "Chapters"),
                     (self.countdown, "Countdowns")):
            tabs.addTab(w, t)
        tabs.currentChanged.connect(lambda *_: self.refresh())
        self.body.addWidget(tabs)

    def add_deadline(self):
        """Opens Countdowns, ready to type a new deadline."""
        self.tabs.setCurrentWidget(self.countdown)
        self.countdown.reset()
        self.countdown.name.setFocus()

    def refresh(self):
        self.pomo.draw()
        self.session.load()
        self.countdown.new_day()

    def shutdown(self):
        self.session.shutdown()
        if self.pomo.mode == "focus":          # do not lose a running session
            self.pomo.stop()


from .tiles import WIDGETS  # noqa: E402

MODULE = {"id": "study", "title": "Study Hub", "icon": "@book", "order": 20, "page": StudyPage, "widgets": WIDGETS}
