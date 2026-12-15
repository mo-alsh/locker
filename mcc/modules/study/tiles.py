"""Study Hub widgets for the notch."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QPushButton

from ...core import profile, ui
from ...core.tiles import Tile, btn, hm, hrow, ibtn, set_ibtn, text
from ...core.timers import clock
from . import countdown, logic


class SessionTile(Tile):
    """The live study timer, with Start, Pause and Finish."""
    heading = "Study session"
    icon = "@book"

    def build(self):
        self.state = self.head
        self.subj = QPushButton()
        self.subj.setObjectName("chip")
        self.subj.setCursor(Qt.PointingHandCursor)
        self.subj.setFocusPolicy(Qt.NoFocus)
        self.subj.setToolTip("Change subject")
        self.subj.clicked.connect(self.pick_subject)
        self.time = text("", 28, bold=True)
        self.start_b = ibtn("@play", self.start, "Start studying", main=True)
        self.pause_b = ibtn("@pause", self.pause, "Pause")
        self.finish_b = ibtn("@stop", self.finish, "Finish and save")
        self.top.insertWidget(2, self.subj)
        self.lay.addWidget(hrow(self.time, None, self.pause_b, self.finish_b, self.start_b, spacing=6))
        self.note, self.note_left = "", 0

    def subject(self):
        s = self.tab()
        return s.watch.subject if s.watch.active else s.subject.currentText()

    def pick_subject(self):
        s = self.tab()
        if not s:
            return
        menu = QMenu(self)
        for name in profile.subjects(self.db):
            a = menu.addAction(name, lambda n=name: self.set_subject(n))
            a.setCheckable(True)
            a.setChecked(name == self.subject())
        menu.exec(self.subj.mapToGlobal(self.subj.rect().bottomLeft()))

    def set_subject(self, name):
        s = self.tab()
        s.subject.setCurrentText(name)
        self.db.set("session_subject", name)
        if s.watch.active:                      # a running session changes subject too
            s.watch.subject = name
            s.watch._save()
        s.draw()
        self.refresh()

    def tab(self):
        page = self.page("study")
        return page.session if page else None

    def refresh(self):
        s = self.tab()
        if not s:
            self.state.setText("Study")
            self.subj.hide()
            self.time.setText("Open the app to start")
            for b in (self.start_b, self.pause_b, self.finish_b):
                b.hide()
            return
        w = s.watch
        self.subj.setText(f"{self.subject()}  ▾")
        if self.note_left > 0:
            self.note_left -= 1
            self.state.setText(self.note)
        else:
            self.state.setText("Studying" if w.running else "Paused" if w.active else "Study")
        self.time.setText(clock(w.seconds) if w.active else f"{hm(logic.totals(self.db)[0])} today")
        self.time.setStyleSheet(f"font-size:28px;font-weight:600;color:{ui.LIME if w.running else ui.TEXT};")
        self.start_b.setVisible(not w.active)
        self.pause_b.setVisible(w.active)
        self.finish_b.setVisible(w.active)
        set_ibtn(self.pause_b, "@pause" if w.running else "@play", "Pause" if w.running else "Resume")

    def say(self, msg):
        if msg:
            self.note, self.note_left = msg, 4

    def start(self):
        s = self.tab()
        s.start()
        self.say(s.msg.text())
        self.refresh()

    def pause(self):
        s = self.tab()
        s.pause()
        self.say(s.msg.text())
        self.refresh()

    def finish(self):
        s = self.tab()
        s.finish()
        self.say(s.msg.text())
        self.app.notify("Study session", s.msg.text())
        self.refresh()


class TodayTile(Tile):
    heading = "Studied today"
    icon = "@chart"
    opens = "study"
    every = 15

    def build(self):
        self.big = text("", 26, bold=True)
        self.small = text("", 12, ui.MUTED)
        self.lay.addWidget(self.big)
        self.lay.addWidget(self.small)

    def refresh(self):
        today, week, total = logic.totals(self.db)
        self.big.setText(hm(today))
        self.small.setText(f"This week {hm(week)} · All time {hm(total)}")


class DeadlineTile(Tile):
    heading = "Next deadline"
    icon = "@calendar"
    opens = "study"
    every = 30

    def build(self):
        countdown.setup(self.db)
        self.big = text("", 24, bold=True)
        self.small = text("", 12, ui.MUTED)
        self.add_b = btn("+  Add deadline", self.add)
        self.lay.addWidget(self.big)
        self.lay.addWidget(self.small)
        self.lay.addWidget(hrow(self.add_b))

    def add(self):
        page = self.page("study")
        self.app.show_page("study")
        self.app.bring_up()
        if page:
            page.add_deadline()

    def refresh(self):
        now = datetime.now()
        ahead = countdown.upcoming(self.db, now)
        self.add_b.setVisible(not ahead)
        self.big.setVisible(bool(ahead))
        if not ahead:
            self.head.setText(self.heading)
            self.small.setText("No deadline yet. Add an exam or due date to count down to it.")
            self.small.setWordWrap(True)
            return
        d = ahead[0]
        due = countdown.when(d)
        n = (due - now).total_seconds() / 86400
        self.head.setText(d["name"])
        self.big.setText(countdown.days_hours(due, now))
        self.big.setStyleSheet(f"font-size:24px;font-weight:700;color:{ui.BAD if n <= 3 else ui.WARN if n <= 14 else ui.TEXT};")
        self.small.setWordWrap(False)
        self.small.setText(f"{due:%a} {due.day} {due:%b} at {due:%H:%M}" + (f" · then {ahead[1]['name']}" if len(ahead) > 1 else ""))


class PomodoroTile(Tile):
    heading = "Pomodoro"
    icon = "@alarm"

    def build(self):
        self.big = text("", 28, bold=True)
        self.start_b = ibtn("@play", self.start, "Start focus", main=True)
        self.pause_b = ibtn("@pause", self.pause, "Pause")
        self.stop_b = ibtn("@stop", self.stop, "Stop")
        self.lay.addWidget(hrow(self.big, None, self.pause_b, self.stop_b, self.start_b, spacing=6))

    def pomo(self):
        page = self.page("study")
        return page.pomo if page else None

    def refresh(self):
        p = self.pomo()
        if not p:
            self.big.setText("Open the app to start")
            for b in (self.start_b, self.pause_b, self.stop_b):
                b.hide()
            return
        idle = p.mode == "idle"
        secs = p.focus.value() * 60 if idle else p.left
        paused = not idle and not p.timer.isActive()
        self.head.setText("Pomodoro" if idle else ("Paused" if paused else "Focus" if p.mode == "focus" else "Break"))
        self.big.setText(clock(secs))
        self.start_b.setVisible(idle)
        self.pause_b.setVisible(not idle)
        self.stop_b.setVisible(not idle)
        set_ibtn(self.pause_b, "@play" if paused else "@pause", "Resume" if paused else "Pause")
        set_ibtn(self.stop_b, "@stop" if p.mode == "focus" else "@next", "Stop" if p.mode == "focus" else "Skip break")

    def start(self):
        p = self.pomo()
        p.start_focus()
        if p.mode == "idle":
            self.head.setText(p.state.text())
            return
        self.refresh()

    def pause(self):
        self.pomo().pause()
        self.refresh()

    def stop(self):
        self.pomo().stop()
        self.refresh()


WIDGETS = [
    {"id": "study.session", "title": "Study timer", "icon": "@book", "make": SessionTile},
    {"id": "study.today", "title": "Hours studied today", "icon": "@chart", "make": TodayTile},
    {"id": "study.deadline", "title": "Next deadline countdown", "icon": "@calendar", "make": DeadlineTile},
    {"id": "study.pomodoro", "title": "Pomodoro", "icon": "@alarm", "make": PomodoroTile},
]
