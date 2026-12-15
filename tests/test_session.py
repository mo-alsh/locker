from datetime import date

from mcc.core import ui
from mcc.modules.study import StudyPage, logic
from mcc.modules.study.session import KEY, Stopwatch, hm


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def run(w, c, seconds):
    for _ in range(seconds):
        c.t += 1
        w.tick()


def test_start_pause_resume_finish(db):
    logic.setup(db)
    c = Clock()
    w = Stopwatch(db, c)
    w.start("Physics")
    run(w, c, 1800)
    w.pause()
    run(w, c, 600)                          # paused time is not counted
    w.resume()
    run(w, c, 1800)
    assert w.finish() == 60
    r = db.one("SELECT * FROM study_sessions")
    assert (r["subject"], r["minutes"]) == ("Physics", 60)
    assert db.get(KEY) is None and db.streak("study") == 1
    assert logic.totals(db) == (60, 60, 60)
    assert logic.weekly_hours(db)[-1][1] == 1.0


def test_crash_brings_session_back_paused(db):
    logic.setup(db)
    c = Clock()
    w = Stopwatch(db, c)
    w.start("Maths")
    run(w, c, 600)                          # app dies here, without any goodbye
    c.t += 5000
    again = Stopwatch(db, c)
    assert again.active and not again.running and again.subject == "Maths"
    assert 600 - 15 <= again.seconds <= 600
    run(again, c, 100)
    assert again.seconds <= 600
    again.resume()
    run(again, c, 60)
    assert again.finish() >= 10


def test_sleep_is_not_counted(db):
    logic.setup(db)
    c = Clock()
    w = Stopwatch(db, c)
    w.start("Maths")
    run(w, c, 120)
    c.t += 8 * 3600                         # laptop lid closed overnight
    w.tick()
    run(w, c, 60)
    assert w.finish() == 3


def test_under_a_minute_is_not_saved(db):
    logic.setup(db)
    c = Clock()
    w = Stopwatch(db, c)
    w.start("Maths")
    run(w, c, 59)
    assert w.finish() == 0
    assert logic.total_minutes(db) == 0 and not w.active


def test_tab(make_page, monkeypatch):
    page = make_page(StudyPage)
    t = page.session
    t.subject.setCurrentText("Science")
    t.start()
    assert t.state.text() == "Studying Science" and t.start_b.isHidden() and not t.finish_b.isHidden()
    page.pomo.start_focus()
    assert page.pomo.mode == "idle"         # no double counting
    t.watch.seconds = 5400
    t.draw()
    assert t.clock.text() == "01:30:00"
    t.pause()
    assert t.pause_b.text() == "Resume"
    page.pomo.start_focus()
    t.pause()
    assert not t.watch.running and "Pomodoro" in t.msg.text()
    page.pomo.stop()
    t.finish()
    assert "1h 30m of Science" in t.msg.text() and t.totals["Today"].text() == "1h 30m"
    assert t.list.count() == 1
    t.start()
    t.watch.seconds = 600
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: False)
    t.discard()
    assert t.watch.active and t.watch.seconds >= 600
    t.list.setCurrentRow(0)
    t.delete()
    assert t.list.count() == 1
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    t.discard()
    assert not t.watch.active
    t.list.setCurrentRow(0)
    t.delete()
    assert t.list.count() == 0 and not page.db.active_days("study")
    t.start()
    t.watch.seconds = 300
    page.shutdown()                         # quitting keeps it
    assert page.db.get(KEY)["seconds"] >= 300


def test_hm():
    assert (hm(0), hm(59), hm(60), hm(150)) == ("0m", "59m", "1h 0m", "2h 30m")

def test_day_by_day(make_page):
    from datetime import timedelta
    page = make_page(StudyPage)
    db = page.db
    today = date.today()
    rows = [(today, "Physics", 50), (today, "Maths", 25.5), (today, "Physics", 40),
            (today - timedelta(1), "Arabic", 30), (today - timedelta(9), "Business", 125)]
    for d, s, m in rows:
        db.execute("INSERT INTO study_sessions(subject, minutes, at) VALUES(?,?,?)", (s, m, f"{d.isoformat()}T21:00:00"))
    got = logic.daily_totals(db)
    assert [(d, round(t, 1)) for d, t, _ in got] == [(today, 115.5), (today - timedelta(1), 30), (today - timedelta(9), 125)]
    assert got[0][2] == [("Physics", 90), ("Maths", 25.5)]
    assert len(logic.daily_totals(db, 2)) == 2
    t = page.session
    t.load()
    top = [t.days.topLevelItem(i) for i in range(t.days.topLevelItemCount())]
    assert [(i.text(0), i.text(1)) for i in top[:2]] == [("Today", "1h 56m"), ("Yesterday", "30m")]
    assert top[2].text(1) == "2h 5m" and top[2].text(0).startswith((today - timedelta(9)).strftime("%a"))
    assert [(top[0].child(i).text(0), top[0].child(i).text(1)) for i in range(2)] == [("Physics", "1h 30m"), ("Maths", "26m")]
    assert t.no_days.isHidden()


def test_day_by_day_empty(make_page):
    t = make_page(StudyPage).session
    assert t.days.topLevelItemCount() == 0 and not t.no_days.isHidden()


def test_edit_session_rules(db):
    from datetime import datetime, timedelta
    import pytest
    logic.setup(db)
    now = datetime(2026, 12, 3, 23, 0)
    db.execute("INSERT INTO study_sessions(subject, minutes, at) VALUES('Physics', 143, '2026-12-03T00:05:00')")
    db.mark_active("study", date(2026, 12, 3))
    sid = db.value("SELECT id FROM study_sessions")
    logic.edit_session(db, sid, "Maths", datetime(2026, 12, 2, 23, 50), 90, now=now)
    r = db.one("SELECT * FROM study_sessions")
    assert (r["subject"], r["minutes"], r["at"]) == ("Maths", 90, "2026-12-02T23:50:00")
    assert db.active_days("study") == {date(2026, 12, 2)}          # streak moves with it
    for subject, when, m in (("", now, 30), ("Maths", now, 0), ("Maths", now, 24 * 60 + 1),
                             ("Maths", now + timedelta(hours=1), 30)):
        with pytest.raises(ValueError):
            logic.edit_session(db, sid, subject, when, m, now=now)
    with pytest.raises(ValueError):
        logic.edit_session(db, 999, "Maths", now, 30, now=now)
    assert db.one("SELECT minutes FROM study_sessions")[0] == 90


def test_edit_dialog(make_page, monkeypatch):
    from datetime import datetime
    from PySide6.QtCore import QDateTime
    from mcc.modules.study.session import EditDialog
    page = make_page(StudyPage)
    db, t = page.db, page.session
    db.execute("INSERT INTO study_sessions(subject, minutes, at) VALUES('Physics', 74.4, '2026-12-01T22:33:17')")
    t.load()
    t.list.setCurrentRow(-1)
    t.edit()
    assert "Click a saved session" in t.msg.text()
    row = db.one("SELECT * FROM study_sessions")
    d = EditDialog(t, row)
    assert (d.subject.currentText(), d.hours.value(), d.minutes.value()) == ("Physics", 1, 14)
    d.save()                                                        # nothing changed: nothing lost
    r = db.one("SELECT * FROM study_sessions")
    assert (r["minutes"], r["at"]) == (74.4, "2026-12-01T22:33:17")
    d = EditDialog(t, r)
    d.subject.setCurrentText("English")
    d.hours.setValue(2)
    d.minutes.setValue(5)
    d.finished.setDateTime(QDateTime(datetime(2026, 12, 2, 20, 15, 0)))
    d.save()
    r = db.one("SELECT * FROM study_sessions")
    assert (r["subject"], r["minutes"], r["at"]) == ("English", 125, "2026-12-02T20:15:00") and d.result()
    d = EditDialog(t, r)
    d.hours.setValue(0)
    d.minutes.setValue(0)
    d.save()
    assert "between 1 minute" in d.msg.text() and db.one("SELECT minutes FROM study_sessions")[0] == 125
    db.execute("UPDATE study_sessions SET subject='Old subject'")
    d = EditDialog(t, db.one("SELECT * FROM study_sessions"))
    assert d.subject.currentText() == "Old subject"                 # a removed subject still shows
    monkeypatch.setattr(EditDialog, "exec", lambda self: (self.hours.setValue(3), self.save(), self.result())[-1])
    t.load()
    t.list.setCurrentRow(0)
    t.edit()
    assert t.msg.text() == "Session updated." and "3h 5m" in t.list.item(0).text()
