"""Home screen logic: quote of the day, streaks, badges, game scores."""
from datetime import date

from ...core import notes
from ..study import logic as study

# Original lines written for this app, so no one is misquoted.
QUOTES = [
    "One honest hour beats three distracted ones.", "Small sets, done often, build big muscles and big brains.",
    "You do not need to feel ready. You need to start.", "The question you keep missing is the one worth learning.",
    "Progress is quiet. Log it so you can hear it.", "Train the weak side first.",
    "A plan for today is worth more than a perfect plan for next month.", "Every day, one step.",
    "Rest is part of the programme, not a break from it.", "Understand it once, and you never have to memorise it.",
    "The exam rewards what you practised, not what you planned.", "Slow reps, full range, no shortcuts.",
    "Ask the question today. It is heavier tomorrow.", "Whoever works hard, finds.",
    "Win the first ten minutes and the rest follows.", "A missed day is a dot. Two missed days is a line.",
    "Make the next rep the best rep.", "Mistakes in practice are marks saved in June.",
    "Focus is a muscle. Every session makes it stronger.", "Done and checked beats fast and wrong.",
    "Nobody sees the warm-up, everybody sees the result.", "If it is hard to start, make the start smaller.",
    "Knowledge is light.", "Good aim comes from calm hands.",
    "Teach it to someone and find out what you know.", "Consistency is a talent anyone can have.",
    "You are one Pomodoro away from a better mood.", "Write the formula, then the numbers, then breathe.",
]


def quote(today=None):
    return QUOTES[(today or date.today()).toordinal() % len(QUOTES)]


SCHEMA = """
CREATE TABLE IF NOT EXISTS game_scores(id INTEGER PRIMARY KEY, game TEXT, score REAL, day TEXT);
CREATE TABLE IF NOT EXISTS badges(id TEXT PRIMARY KEY, day TEXT);
"""


def setup(db):
    db.ensure(SCHEMA)
    db.ensure(study.SCHEMA)


def streaks(db, today=None):
    return {"study": db.streak("study", today)}


def save_score(db, game, score):
    db.execute("INSERT INTO game_scores(game, score, day) VALUES(?,?,?)", (game, score, date.today().isoformat()))


def best(db, game):
    return db.value("SELECT MIN(score) FROM game_scores WHERE game=?", (game,))


def badge_list(db):
    """[(id, icon, name, how, progress, goal)]"""
    s = streaks(db)
    ticked = sum(notes.progress(l)[0] for l in notes.checklists(db))
    written = len(notes.notes(db))
    hours = study.total_minutes(db) / 60
    react = best(db, "reaction")
    return [
        ("first_focus", "🎯", "First focus", "Finish one Pomodoro", db.get("pomodoros", 0), 1),
        ("ten_hours", "⏳", "Ten hours", "Study for 10 hours", hours, 10),
        ("study7", "🔥", "Study week", "7 day study streak", s["study"], 7),
        ("study30", "🏆", "Study month", "30 day study streak", s["study"], 30),
        ("physics", "📚", "Book complete", "Finish every chapter in your book", study.overall_percent(db), 100),
        ("tasks25", "✅", "Getting it done", "Tick off 25 tasks in your lists", ticked, 25),
        ("notes10", "📝", "Note taker", "Write 10 notes", written, 10),
        ("quick", "⚡", "Quick hands", "React in under 220 ms", react is not None and react < 220, 1),
        ("tidy", "🧹", "Tidy PC", "Sort Downloads once", db.get("sorted_once", False), 1),
    ]


def update_badges(db):
    """Saves newly earned badges (kept for good) and returns their names."""
    new = []
    for bid, _, name, _, have, goal in badge_list(db):
        if have >= goal and not db.one("SELECT 1 FROM badges WHERE id=?", (bid,)):
            db.execute("INSERT INTO badges VALUES(?,?)", (bid, date.today().isoformat()))
            new.append(name)
    return new


def earned(db):
    return {r[0] for r in db.query("SELECT id FROM badges")}
