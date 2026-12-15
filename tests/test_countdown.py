from datetime import date, timedelta

import pytest
from PySide6.QtCore import QDate

from mcc.core import ui
from mcc.modules.study import StudyPage, countdown as c

D = date(2026, 12, 1)


def test_days_left():
    assert c.left_text(date(2027, 1, 22), D) == "52 days left"
    assert c.left_text(D, D) == "Today!"
    assert c.left_text(D + timedelta(1), D) == "Tomorrow"
    assert c.left_text(D - timedelta(1), D) == "Yesterday"
    assert c.left_text(D - timedelta(5), D) == "5 days ago"
    assert c.left_text(date(2028, 3, 1), date(2028, 2, 28)) == "2 days left"      # leap year


def test_a_new_person_starts_with_no_deadlines(db):
    c.setup(db)
    c.setup(db)
    assert c.all_deadlines(db) == []                   # nobody else's exam dates are built in


def test_save_rules_and_order(db):
    c.setup(db)
    c.save(db, "  Physics   project ", D + timedelta(3), today=D)
    c.save(db, "مشروع", D, today=D)
    db.execute("INSERT INTO deadlines(name, day) VALUES('Old', '2026-11-01')")
    assert [r["name"] for r in c.all_deadlines(db, D)] == ["مشروع", "Physics project", "Old"]
    for name, day in (("   ", D), ("Late", D - timedelta(1))):
        with pytest.raises(ValueError):
            c.save(db, name, day, today=D)


def test_tab(make_page, monkeypatch):
    t = make_page(StudyPage).countdown
    assert t.area.count() == 1                          # the "no deadlines" note
    t.save()
    assert "name" in t.msg.text() and t.area.count() == 1
    d = date.today() + timedelta(days=10)
    t.name.setText("Business project")
    t.day.setDate(QDate(d.year, d.month, d.day))
    t.save()
    assert t.area.count() == 1 and t.name.text() == ""
    row = next(r for r in c.all_deadlines(t.db) if r["name"] == "Business project")
    assert c.left_text(date.fromisoformat(row["day"])) == "10 days left"
    t.edit(row)
    t.name.setText("Business report")
    t.save()
    names = [r["name"] for r in c.all_deadlines(t.db)]
    assert "Business report" in names and "Business project" not in names and t.editing is None
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: False)
    t.remove(row)
    assert t.area.count() == 1 and c.all_deadlines(t.db)
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    t.edit(row)
    t.remove(row)
    assert t.area.count() == 1 and t.editing is None and not c.all_deadlines(t.db)
    t.shown = date.today() - timedelta(days=1)          # midnight passed
    t.new_day()
    assert t.shown == date.today()
    for r in c.all_deadlines(t.db):
        t.remove(r)
    assert t.area.count() == 1                          # the "no deadlines" note
