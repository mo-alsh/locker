"""Countdowns: name a deadline, pick its date and time, see the days and hours left."""
from datetime import date, datetime, time, timedelta

from PySide6.QtCore import QDate, QTime, QTimer
from PySide6.QtWidgets import QDateEdit, QLineEdit, QTimeEdit, QVBoxLayout, QWidget

from ...core import ui

SCHEMA = "CREATE TABLE IF NOT EXISTS deadlines(id INTEGER PRIMARY KEY, name TEXT, day TEXT, at TEXT DEFAULT '09:00');"
DEFAULT_TIME = time(9, 0)


def setup(db):
    db.ensure(SCHEMA)                               # starts empty: the first-run screen or you add deadlines
    if not db.one("SELECT 1 FROM pragma_table_info('deadlines') WHERE name='at'"):   # from before deadlines had a time
        db.execute("ALTER TABLE deadlines ADD COLUMN at TEXT DEFAULT '09:00'")


def save(db, name, day, deadline_id=None, today=None, at=DEFAULT_TIME):
    """Add a deadline, or change one. Raises ValueError with a clear reason."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Give your deadline a name")
    if day < (today or date.today()):
        raise ValueError("That date has already passed")
    hhmm = f"{at:%H:%M}"
    if deadline_id:
        db.execute("UPDATE deadlines SET name=?, day=?, at=? WHERE id=?", (name, day.isoformat(), hhmm, deadline_id))
    else:
        db.execute("INSERT INTO deadlines(name, day, at) VALUES(?,?,?)", (name, day.isoformat(), hhmm))


def delete(db, deadline_id):
    db.execute("DELETE FROM deadlines WHERE id=?", (deadline_id,))


def all_deadlines(db, today=None):
    """Next one first, finished ones last."""
    today = (today or date.today()).isoformat()
    return db.query("SELECT * FROM deadlines ORDER BY day<?, day, at, id", (today,))


def when(d):
    """The date and time a saved deadline is due."""
    try:
        at = time.fromisoformat((d["at"] if "at" in d.keys() else None) or "09:00")
    except ValueError:
        at = DEFAULT_TIME
    return datetime.combine(date.fromisoformat(d["day"]), at)


def upcoming(db, now=None):
    """Deadlines still ahead, next one first."""
    now = now or datetime.now()
    return sorted((d for d in all_deadlines(db) if when(d) > now), key=when)


def days_hours(due, now=None):
    """"38 days 5 hours", "5 hours 20 min", "12 min" or "Now"."""
    secs = int((due - (now or datetime.now())).total_seconds())
    if secs < 60:
        return "Now"
    days, rest = divmod(secs, 86400)
    hours, rest = divmod(rest, 3600)
    mins = rest // 60

    def n(v, word):
        return f"{v} {word}" + ("" if v == 1 else "s")
    if days:
        return n(days, "day") + (" " + n(hours, "hour") if hours else "")
    if hours:
        return n(hours, "hour") + (f" {mins} min" if mins else "")
    return f"{mins} min"


def left_text(day, today=None):
    n = (day - (today or date.today())).days
    if n == 0:
        return "Today!"
    if n == 1:
        return "Tomorrow"
    if n == -1:
        return "Yesterday"
    return f"{n} days left" if n > 0 else f"{-n} days ago"


class CountdownTab(QWidget):
    def __init__(self, page):
        super().__init__()
        self.db, self.editing = page.db, None
        setup(self.db)
        l = QVBoxLayout(self)
        self.name, self.day, self.at = QLineEdit(), QDateEdit(), QTimeEdit()
        self.at.setDisplayFormat("HH:mm")
        self.name.setPlaceholderText("Name, for example: Science project")
        self.name.setMaxLength(60)
        self.name.returnPressed.connect(self.save)
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("ddd d MMM yyyy")
        self.day.setMinimumWidth(190)
        self.save_b = ui.button("Start countdown", self.save, "primary")
        self.cancel_b = ui.button("Cancel", self.reset)
        self.msg = ui.label("", 15, ui.WARN)
        l.addWidget(ui.card(self.name, ui.row(ui.label("Date", wrap=False), self.day, ui.label("Time", wrap=False), self.at,
                                                              self.save_b, self.cancel_b), self.msg,
                            heading="New deadline"))
        self.area = QVBoxLayout()
        self.area.setSpacing(12)
        l.addLayout(self.area)
        l.addStretch()
        self.reset()
        self.load()
        self.timer = QTimer(self)                   # the hours left change, so redraw every minute
        self.timer.timeout.connect(self.tick)
        self.timer.start(60_000)

    def tick(self):
        if self.isVisible():
            self.load()
        else:
            self.new_day()

    def new_day(self):
        if self.shown != date.today():
            self.load()

    def set_date(self, d):
        self.day.setDate(QDate(d.year, d.month, d.day))

    def reset(self):
        self.editing = None
        self.name.clear()
        self.set_date(date.today() + timedelta(days=7))
        self.at.setTime(QTime(9, 0))
        self.save_b.setText("Start countdown")
        self.cancel_b.hide()
        self.msg.setText("")

    def save(self):
        try:
            save(self.db, self.name.text(), self.day.date().toPython(), self.editing, at=self.at.time().toPython())
        except ValueError as e:
            self.msg.setText(str(e) + ".")
            return
        self.reset()
        self.load()

    def edit(self, d):
        self.editing = d["id"]
        self.name.setText(d["name"])
        self.set_date(date.fromisoformat(d["day"]))
        due = when(d)
        self.at.setTime(QTime(due.hour, due.minute))
        self.save_b.setText("Save changes")
        self.cancel_b.show()
        self.msg.setText(f"Editing {d['name']}")
        self.name.setFocus()

    def remove(self, d):
        if ui.confirm(self, "Delete deadline", f"Delete the countdown for {d['name']}?", "Delete"):
            delete(self.db, d["id"])
            if self.editing == d["id"]:
                self.reset()
            self.load()

    def load(self):
        ui.clear(self.area)
        self.shown = date.today()
        rows = all_deadlines(self.db)
        now = datetime.now()
        for d in rows:
            due = when(d)
            n = (due.date() - self.shown).days
            color = ui.MUTED if due <= now else ui.BAD if n <= 3 else ui.WARN if n <= 14 else None
            big = days_hours(due, now) + " left" if due > now else left_text(due.date())
            self.area.addWidget(ui.card(
                ui.label(d["name"], 18, bold=True), ui.label(big, 34, color, bold=True),
                ui.row(ui.label(f"{due:%A} {due.day} {due:%B %Y} at {due:%H:%M}", 14, ui.MUTED, wrap=False), None, ui.button("Edit", lambda d=d: self.edit(d)),
                       ui.button("Delete", lambda d=d: self.remove(d)))))
        if not rows:
            self.area.addWidget(ui.muted("No deadlines yet. Add your first one above."))
