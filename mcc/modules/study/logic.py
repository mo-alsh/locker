"""Study Hub logic: study sessions."""
from datetime import date, datetime, timedelta

from ...core.db import now

SCHEMA = """
CREATE TABLE IF NOT EXISTS study_sessions(id INTEGER PRIMARY KEY, subject TEXT, minutes REAL, at TEXT);
"""


def setup(db):
    db.ensure(SCHEMA)
    if db.get("chapters_count") is not None or db.value(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='chapters'"):
        db.execute("DROP TABLE IF EXISTS chapters")       # the Chapters tab was taken out in 1.1.6
        for key in ("chapters_count", "book_name"):
            db.unset(key)


# -- sessions -----------------------------------------------------------
def log_session(db, subject, minutes):
    db.execute("INSERT INTO study_sessions(subject, minutes, at) VALUES(?,?,?)", (subject, minutes, now()))
    db.mark_active("study")


def minutes_by_subject(db, since):
    return db.query("SELECT subject, SUM(minutes) m FROM study_sessions WHERE at>=? GROUP BY subject ORDER BY m DESC",
                    (since.isoformat(),))


def daily_totals(db, days=None):
    """[(day, total minutes, [(subject, minutes)])], newest day first.
    Covers timed sessions and Pomodoros, each counted on the day it was saved."""
    out = {}
    for r in db.query("SELECT substr(at, 1, 10) day, subject, SUM(minutes) m FROM study_sessions "
                      "GROUP BY day, subject ORDER BY day DESC, m DESC"):
        out.setdefault(r["day"], []).append((r["subject"], r["m"]))
    rows = [(date.fromisoformat(d), sum(m for _, m in subs), subs) for d, subs in out.items()]
    return rows[:days] if days else rows


def total_minutes(db):
    return db.value("SELECT SUM(minutes) FROM study_sessions", default=0)


def totals(db, today=None):
    """Minutes (today, this week from Monday, all time)."""
    today = today or date.today()
    since = lambda d: db.value("SELECT SUM(minutes) FROM study_sessions WHERE at>=?", (d.isoformat(),), 0)
    return since(today), since(today - timedelta(days=today.weekday())), total_minutes(db)


def weekly_hours(db, weeks=8, today=None):
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    out = []
    for i in range(weeks - 1, -1, -1):
        a = monday - timedelta(weeks=i)
        m = db.value("SELECT SUM(minutes) FROM study_sessions WHERE at>=? AND at<?",
                     (a.isoformat(), (a + timedelta(days=7)).isoformat()), 0)
        out.append((f"{a.day} {a:%b}", round(m / 60, 1)))
    return out


def _sync_day(db, day):
    """The study streak follows the saved sessions on that day."""
    if db.one("SELECT 1 FROM study_sessions WHERE substr(at, 1, 10)=?", (day,)):
        db.mark_active("study", date.fromisoformat(day))
    else:
        db.execute("DELETE FROM activity WHERE kind='study' AND day=?", (day,))


def delete_session(db, session_id):
    day = db.value("SELECT substr(at, 1, 10) FROM study_sessions WHERE id=?", (session_id,))
    db.execute("DELETE FROM study_sessions WHERE id=?", (session_id,))
    if day:
        _sync_day(db, day)


def edit_session(db, session_id, subject, finished, minutes, now=None):
    """Change a saved session. finished is when it ended. Raises ValueError."""
    if not subject.strip():
        raise ValueError("Pick a subject")
    if not 1 <= minutes <= 24 * 60:
        raise ValueError("A session must be between 1 minute and 24 hours")
    if finished > (now or datetime.now()):
        raise ValueError("That time is in the future")
    old = db.value("SELECT substr(at, 1, 10) FROM study_sessions WHERE id=?", (session_id,))
    if old is None:
        raise ValueError("That session no longer exists")
    db.execute("UPDATE study_sessions SET subject=?, minutes=?, at=? WHERE id=?",
               (subject.strip(), minutes, finished.isoformat(timespec="seconds"), session_id))
    _sync_day(db, old)
    _sync_day(db, finished.date().isoformat())
