
from PySide6.QtWidgets import QTabWidget

from mcc.core import profile
from mcc.modules.study import StudyPage, logic


def test_chapters_start_empty(db):
    logic.setup(db)
    logic.setup(db)                                    # twice must not duplicate
    assert db.value("SELECT COUNT(*) FROM chapters") == profile.CHAPTERS == logic.count(db)
    assert db.value("SELECT COUNT(*) FROM chapters WHERE title<>''") == 0 and logic.book(db) == ""


def test_your_own_book(db):
    logic.setup(db)
    logic.set_step(db, 1, "read", True)
    logic.set_book(db, "  Biology   for Beginners ", 31)
    assert (logic.book(db), logic.count(db), db.value("SELECT COUNT(*) FROM chapters")) == ("Biology for Beginners", 31, 31)
    logic.set_book(db, "Short book", 3)                # fewer chapters: the rest are kept, just not counted
    assert logic.count(db) == 3 and logic.overall_percent(db) == 11
    import pytest
    with pytest.raises(ValueError):
        logic.set_book(db, "Too long", 100)


def test_paste_titles(db):
    logic.set_book(db, "", 31)
    assert logic.paste_titles(db, "First\nSecond\n\n10. Tenth\nEleventh\nChapter 31 - Last\n32 Too far") == 5
    t = {r["num"]: r["title"] for r in db.query("SELECT * FROM chapters")}
    assert (t[1], t[2], t[3], t[10], t[11], t[31]) == ("First", "Second", "", "Tenth", "Eleventh", "Last")


def test_dates_and_subjects(make_page):
    assert profile.SUBJECTS == ["Maths", "English", "Science"] and not hasattr(profile, "MOCKS")
    p = make_page(StudyPage).pomo
    assert [p.subject.itemText(i) for i in range(p.subject.count())] == profile.SUBJECTS
    p.preset.setCurrentIndex(2)
    p.use_preset()
    assert (p.focus.value(), p.rest.value()) == (50, 10)
    p.focus.setValue(33)
    p.rest.setValue(7)
    assert p.preset.currentData() is None and p.clock.text() == "33:00"
    p.start_focus()
    assert p.total == 33 * 60


def test_pomodoro_logs_and_breaks(make_page):
    page = make_page(StudyPage)
    p = page.pomo
    p.start_focus()
    p.ends = 0
    p.tick()
    assert p.mode == "break" and logic.total_minutes(page.db) == 25
    p.ends = 0
    p.tick()
    assert p.mode == "idle"
    p.start_focus()
    p.left = p.total - 120                             # two minutes in
    p.pause()
    assert p.state.text() == "Paused"
    p.pause()
    p.left = p.total - 120
    p.stop()
    assert logic.total_minutes(page.db) == 27
    p.start_focus()
    p.stop()                                           # under a minute is not logged
    assert logic.total_minutes(page.db) == 27


def test_chapter_ticks_and_tabs(make_page):
    page = make_page(StudyPage)
    logic.set_step(page.db, 1, "read", True)
    assert logic.chapter_percent(page.db.one("SELECT * FROM chapters WHERE num=1")) == 33
    tabs = page.findChild(QTabWidget)
    assert [tabs.tabText(i) for i in range(tabs.count())] == ["Study session", "Pomodoro", "Chapters", "Countdowns"]
