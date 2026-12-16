
from PySide6.QtWidgets import QTabWidget

from mcc.core import profile
from mcc.modules.study import StudyPage, logic


def test_chapters_are_gone(db):
    db.ensure("CREATE TABLE chapters(num INTEGER PRIMARY KEY, title TEXT)")     # from an older version
    db.set("chapters_count", 18)
    logic.setup(db)
    assert not db.value("SELECT 1 FROM sqlite_master WHERE name='chapters'")
    assert db.get("chapters_count") is None and not hasattr(profile, "CHAPTERS")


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


def test_study_tabs(make_page):
    page = make_page(StudyPage)
    tabs = page.findChild(QTabWidget)
    assert [tabs.tabText(i) for i in range(tabs.count())] == ["Study session", "Pomodoro", "Countdowns"]
