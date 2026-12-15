"""Countdowns: name a deadline, pick its date, see the days left."""
from datetime import date, timedelta

from PySide6.QtCore import QDate, QTimer
from PySide6.QtWidgets import QDateEdit, QLineEdit, QVBoxLayout, QWidget

from ...core import ui

SCHEMA = "CREATE TABLE IF NOT EXISTS deadlines(id INTEGER PRIMARY KEY, name TEXT, day TEXT);"


def setup(db):
    db.ensure(SCHEMA)                               # starts empty: the first-run screen or you add deadlines


def save(db, name, day, deadline_id=None, today=None):
    """Add a deadline, or change one. Raises ValueError with a clear reason."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Give your deadline a name")
    if day < (today or date.today()):
        raise ValueError("That date has already passed")
    if deadline_id:
        db.execute("UPDATE deadlines SET name=?, day=? WHERE id=?", (name, day.isoformat(), deadline_id))
    else:
        db.execute("INSERT INTO deadlines(name, day) VALUES(?,?)", (name, day.isoformat()))


def delete(db, deadline_id):
    db.execute("DELETE FROM deadlines WHERE id=?", (deadline_id,))


def all_deadlines(db, today=None):
    """Next one first, finished ones last."""
    today = (today or date.today()).isoformat()
    return db.query("SELECT * FROM deadlines ORDER BY day<?, day, id", (today,))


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
        self.name, self.day = QLineEdit(), QDateEdit()
        self.name.setPlaceholderText("Name, for example: Science project")
        self.name.setMaxLength(60)
        self.name.returnPressed.connect(self.save)
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("ddd d MMM yyyy")
        self.day.setMinimumWidth(190)
        self.save_b = ui.button("Start countdown", self.save, "primary")
        self.cancel_b = ui.button("Cancel", self.reset)
        self.msg = ui.label("", 15, ui.WARN)
        l.addWidget(ui.card(self.name, ui.row(ui.label("Date", wrap=False), self.day, self.save_b, self.cancel_b), self.msg,
                            heading="New deadline"))
        self.area = QVBoxLayout()
        self.area.setSpacing(12)
        l.addLayout(self.area)
        l.addStretch()
        self.reset()
        self.load()
        self.timer = QTimer(self)                   # the app stays open for days, so follow midnight
        self.timer.timeout.connect(self.new_day)
        self.timer.start(60_000)

    def new_day(self):
        if self.shown != date.today():
            self.load()

    def set_date(self, d):
        self.day.setDate(QDate(d.year, d.month, d.day))

    def reset(self):
        self.editing = None
        self.name.clear()
        self.set_date(date.today() + timedelta(days=7))
        self.save_b.setText("Start countdown")
        self.cancel_b.hide()
        self.msg.setText("")

    def save(self):
        try:
            save(self.db, self.name.text(), self.day.date().toPython(), self.editing)
        except ValueError as e:
            self.msg.setText(str(e) + ".")
            return
        self.reset()
        self.load()

    def edit(self, d):
        self.editing = d["id"]
        self.name.setText(d["name"])
        self.set_date(date.fromisoformat(d["day"]))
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
        for d in rows:
            day = date.fromisoformat(d["day"])
            n = (day - self.shown).days
            color = ui.MUTED if n < 0 else ui.BAD if n <= 3 else ui.WARN if n <= 14 else None
            self.area.addWidget(ui.card(
                ui.label(d["name"], 18, bold=True), ui.label(left_text(day), 34, color, bold=True),
                ui.row(ui.label(f"{day:%A} {day.day} {day:%B %Y}", 14, ui.MUTED, wrap=False), None, ui.button("Edit", lambda d=d: self.edit(d)),
                       ui.button("Delete", lambda d=d: self.remove(d)))))
        if not rows:
            self.area.addWidget(ui.muted("No deadlines yet. Add your first one above."))
