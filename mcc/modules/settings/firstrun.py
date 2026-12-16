"""The welcome screen a new person sees the first time Locker opens."""
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QCheckBox, QDateEdit, QDialog, QLineEdit, QVBoxLayout

from ...core import profile, ui


class FirstRun(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle(f"Welcome to {profile.APP_NAME}")
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(10)
        v.addWidget(ui.label(f"Welcome to {profile.APP_NAME} 👋", 24, bold=True))
        v.addWidget(ui.muted("A few details to set things up. Everything stays on this PC, and you can change it later "
                             "in Settings."))
        self.name = QLineEdit()
        self.name.setPlaceholderText("Your first name")
        self.name.setMaxLength(40)
        self.subjects = QLineEdit()
        self.subjects.setPlaceholderText("For example: Maths, English, Biology")
        self.has_deadline = QCheckBox("Count down to an exam or deadline")
        self.deadline = QLineEdit()
        self.deadline.setPlaceholderText("Its name, for example: Summer exams")
        self.deadline.setMaxLength(60)
        self.deadline.setMinimumWidth(270)
        self.day = QDateEdit(QDate.currentDate().addDays(30))
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("ddd d MMM yyyy")
        self.has_deadline.toggled.connect(self.deadline.setEnabled)
        self.has_deadline.toggled.connect(self.day.setEnabled)
        self.has_deadline.setChecked(False)
        self.deadline.setEnabled(False)
        self.day.setEnabled(False)
        self.msg = ui.label("", 14, ui.WARN)
        for w in (ui.label("Name", 14, ui.MUTED), self.name, ui.label("Courses or disciplines, separated by commas", 14, ui.MUTED),
                  self.subjects, self.has_deadline, ui.row(self.deadline, self.day), self.msg):
            v.addWidget(w)
        v.addSpacing(6)
        v.addWidget(ui.row(None, ui.button("Skip for now", self.skip, "ghost"), ui.button("Get started", self.save, "primary")))
        self.name.setFocus(Qt.OtherFocusReason)

    def save(self):
        subjects = list(dict.fromkeys(s.strip() for s in self.subjects.text().split(",") if s.strip()))
        if self.has_deadline.isChecked():
            from ..study import countdown
            countdown.setup(self.db)
            try:
                countdown.save(self.db, self.deadline.text(), self.day.date().toPython())
            except ValueError as e:
                self.msg.setText(str(e) + ".")
                return
        if self.name.text().strip():
            self.db.set("name", self.name.text().strip())
        if subjects:
            self.db.set("subjects", subjects)
        self.db.set("setup_done", True)
        self.accept()

    def skip(self):
        self.db.set("setup_done", True)
        self.reject()


def needed(db):
    """Only for someone new. Anyone who already has data is left alone."""
    if db.get("setup_done"):
        return False
    if db.get("name") or db.get("subjects") or db.value("SELECT COUNT(*) FROM settings", default=0) > 3:
        db.set("setup_done", True)
        return False
    return True
