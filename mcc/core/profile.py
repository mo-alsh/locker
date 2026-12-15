"""About the person using Locker. Nothing personal is built in: the first-run screen
and Settings fill these in, and they are saved in the data folder only."""

APP_NAME = "Locker"
SUBJECTS = ["Maths", "English", "Science"]          # until you set your own
CHAPTERS = 20                                       # chapters in your book, until you set your own
POMODORO_PRESETS = [(25, 5), (40, 10), (50, 10), (90, 20)]


def name(db):
    return db.get("name", "")


def greeting(db):
    return db.get("greeting", "Hi")


def subjects(db):
    return db.get("subjects") or SUBJECTS


def first_subject(db):
    return subjects(db)[0]
