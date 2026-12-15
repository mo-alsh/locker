"""Study Hub logic: study sessions and the chapters of the book you are working through."""
from datetime import date, datetime, timedelta

from ...core import profile
from ...core.db import now

STEPS = ["read", "notes", "questions"]
MAX_CHAPTERS = 99

SCHEMA = """
CREATE TABLE IF NOT EXISTS study_sessions(id INTEGER PRIMARY KEY, subject TEXT, minutes REAL, at TEXT);
CREATE TABLE IF NOT EXISTS chapters(num INTEGER PRIMARY KEY, title TEXT,
    read INTEGER DEFAULT 0, notes INTEGER DEFAULT 0, questions INTEGER DEFAULT 0);
"""


def count(db):
    """How many chapters your book has."""
    return max(1, min(MAX_CHAPTERS, int(db.get("chapters_count", profile.CHAPTERS))))


def book(db):
    return db.get("book_name", "")


def set_book(db, name, chapters):
    """Your book's name and how many chapters it has. Ticks and titles are kept."""
    if not 1 <= chapters <= MAX_CHAPTERS:
        raise ValueError(f"Pick between 1 and {MAX_CHAPTERS} chapters")
    db.set("book_name", " ".join(name.split())[:80])
    db.set("chapters_count", chapters)
    setup(db)


def setup(db):
    db.ensure(SCHEMA)
    with db.bulk():
        for i in range(1, count(db) + 1):
            db.execute("INSERT OR IGNORE INTO chapters(num, title) VALUES(?, '')", (i,))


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


# -- chapters -------------------------------------------
def set_step(db, num, step, on):
    assert step in STEPS
    db.execute(f"UPDATE chapters SET {step}=? WHERE num=?", (int(on), num))


def paste_titles(db, text):
    """One title per line, in order from chapter 1. A leading number such as
    '5.' or 'Chapter 5 -' picks that chapter instead. Returns how many were set."""
    import re
    n, nxt = 0, 1
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"(?:chapter|ch\.?)?\s*(\d{1,2})\s*[.:)\-–]*\s+(.+)", line, re.I)
        num, name = (int(m[1]), m[2].strip()) if m else (nxt, line)
        if 1 <= num <= count(db):
            db.execute("UPDATE chapters SET title=? WHERE num=?", (name, num))
            n += 1
        nxt = num + 1
    return n


def chapter_percent(c):
    return round(100 * sum(c[s] for s in STEPS) / len(STEPS))


def overall_percent(db):
    n = count(db)
    done = db.value("SELECT SUM(read + notes + questions) FROM chapters WHERE num<=?", (n,), default=0)
    return round(100 * done / (n * len(STEPS)))
