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


GAMES = [                                             # (id, name, how to play)
    ("reaction", "Reaction test", "Click as soon as it turns green"),
    ("rush", "Target rush", "Hit 15 targets as fast as you can"),
    ("hunt", "Number hunt", "Click the numbers in order before time runs out. The board grows with the levels"),
    ("colours", "Colour match", "Pick the colour the word is written in, not the word. A mistake adds 2 seconds"),
    ("memory", "Memory tiles", "Remember which tiles light up. One more every level"),
    ("odd_game", "Odd one out", "Find the tile with a slightly different shade. It gets harder to see every level"),
    ("order_game", "Repeat the order", "Watch the tiles light up, then click them in the same order. One more every level"),
    ("dots_game", "Follow the dots", "Keep your eyes on the green dots while they all move, then click them"),
    ("sums", "Quick sums", "Three sums a level, against the clock. They get harder"),
    ("runner", "Lane runner", "Dodge, jump and duck as far as you can. It gets faster and faster"),
    ("flyer", "Gap flyer", "Flap through the gaps. They get smaller, faster and then start to move"),
    ("tower", "Tower stack", "Drop each block on the last one. What hangs over is cut off"),
]
RECORDS = {"runner": "point", "flyer": "gate", "tower": "block"}     # one run until you crash, and what its score counts
HIGHER = {"hunt", "memory", "odd_game", "order_game", "dots_game", "sums", *RECORDS}     # more is better, unlike a time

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
    pick = "MAX" if game in HIGHER else "MIN"
    return db.value(f"SELECT {pick}(score) FROM game_scores WHERE game=?", (game,))


def score_text(game, score):
    if game in RECORDS:
        return f"{score:.0f} {RECORDS[game]}{'' if round(score) == 1 else 's'}"
    return f"level {score:.0f}" if game in HIGHER else f"{score:.0f} ms" if game == "reaction" else f"{score:.2f} s"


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
