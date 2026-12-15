"""SQLite storage. One file, no accounts, no cloud.

Each module calls `db.execute/query` with plain SQL. Tables are created by
`db.ensure(schema)`, so a new module can bring its own tables.
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from .paths import data_dir

CORE_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS activity(kind TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY(kind, day));
"""


class Database:
    def __init__(self, path=None):
        self.con = sqlite3.connect(str(path or data_dir() / "mcc.db"), isolation_level=None)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA synchronous=NORMAL")
        self.ensure(CORE_SCHEMA)

    def ensure(self, schema):
        self.con.executescript(schema)

    def execute(self, sql, args=()):
        return self.con.execute(sql, args)

    @contextmanager
    def bulk(self):
        """Group many writes into one fast save (all or nothing)."""
        self.con.execute("BEGIN")
        try:
            yield
        except BaseException:
            self.con.execute("ROLLBACK")
            raise
        self.con.execute("COMMIT")

    def query(self, sql, args=()):
        return self.con.execute(sql, args).fetchall()

    def one(self, sql, args=()):
        return self.con.execute(sql, args).fetchone()

    def value(self, sql, args=(), default=None):
        row = self.one(sql, args)
        return default if row is None or row[0] is None else row[0]

    # -- settings (any JSON value) --------------------------------------
    def get(self, key, default=None):
        row = self.one("SELECT value FROM settings WHERE key=?", (key,))
        return default if row is None else json.loads(row[0])

    def set(self, key, value):
        self.execute(
            "INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )

    def unset(self, key):
        self.execute("DELETE FROM settings WHERE key=?", (key,))

    # -- activity days, used for streaks --------------------------------
    def mark_active(self, kind, day=None):
        day = (day or date.today()).isoformat()
        self.execute("INSERT OR IGNORE INTO activity VALUES(?,?)", (kind, day))

    def active_days(self, kind):
        return {date.fromisoformat(r[0]) for r in self.query("SELECT day FROM activity WHERE kind=?", (kind,))}

    def streak(self, kind, today=None, is_off_day=lambda d: False):
        """Days in a row up to today. Off days (such as Friday for gym) never
        break a streak, and today only counts once it is done."""
        days = self.active_days(kind)
        if not days:
            return 0
        today = today or date.today()
        d, n, first = today, 0, min(days)
        while d >= first:
            if d in days:
                n += 1
            elif d != today and not is_off_day(d):
                break
            d -= timedelta(days=1)
        return n


def now():
    return datetime.now().isoformat(timespec="seconds")
