from datetime import date, timedelta

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from mcc.modules.home import HomePage, logic


def test_quote_changes_daily():
    d = date(2026, 11, 30)
    assert logic.quote(d) == logic.quote(d) != logic.quote(d + timedelta(days=1))


def test_badges_unlock_once_and_stay(db):
    logic.setup(db)
    assert logic.update_badges(db) == []
    db.set("pomodoros", 1)
    assert logic.update_badges(db) == ["First focus"]
    assert logic.update_badges(db) == []
    db.set("pomodoros", 0)
    assert "first_focus" in logic.earned(db)


def test_games(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(500, 260)
    a.reaction()
    QTest.mouseClick(a, Qt.LeftButton)
    assert "Too early" in a.text and not a.timer.isActive()
    a.reaction()
    a.timer.stop()
    a.go()
    QTest.qWait(30)
    QTest.mouseClick(a, Qt.LeftButton)
    assert logic.best(p.db, "reaction") >= 20
    a.rush()
    QTest.mouseClick(a, Qt.LeftButton, pos=QPoint(1, 1))       # a miss
    assert a.hits == 0
    for _ in range(a.TARGETS):
        QTest.mouseClick(a, Qt.LeftButton, pos=a.target.toPoint())
    assert a.state == "idle" and logic.best(p.db, "rush") > 0


def test_whole_app_loads_every_module(qapp, monkeypatch):
    from mcc.app import MainWindow
    from mcc.core.db import Database
    w = MainWindow(Database(":memory:"))
    assert list(w.pages) == ["home", "study", "notes", "cleaner", "notch", "settings"]
    for i in w.pages:
        w.show_page(i)
        assert hasattr(w.pages[i], "body")                     # a real page, not an error label
    w.resize(1180, 780)
    assert not w.grab().isNull()
    w.start_services()
    assert w.notch is not None and w.notch.isVisible()
    w.show_page("cleaner")
    w.pin({"w": "cleaner.downloads"}, "Downloads")              # every page is full, so a new page
    assert "Page 7" in w.hint.text() and w.notch.stack.count() == 7
    w.quit()


def test_settings_change_name_and_subjects(make_page):
    from mcc.core import profile
    from mcc.modules.settings import SettingsPage
    h = make_page(HomePage)
    assert h.hello.text() == "Hi 👋"                            # no name built in
    p = make_page(SettingsPage)
    p.subjects.setText(" , ")
    p.save_me()
    assert profile.subjects(p.db) == profile.SUBJECTS
    p.name.setText("Sam")
    p.subjects.setText("Maths, Art, Maths")
    p.save_me()
    p.db.set("greeting", "Salam")
    h.refresh()
    assert profile.subjects(p.db) == ["Maths", "Art"] and h.hello.text() == "Salam, Sam 👋"


def test_streak_rules(db):
    for d in (23, 24, 25, 26, 28, 29):          # Fri 27 Nov 2026 is off
        db.mark_active("gym", date(2026, 11, d))
    assert db.streak("gym", date(2026, 11, 30), lambda d: d.weekday() == 4) == 6
    assert db.streak("gym", date(2026, 11, 30)) == 2
    assert db.streak("gym", date(2026, 12, 2)) == 0
    assert db.streak("none") == 0
