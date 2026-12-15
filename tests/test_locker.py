"""Locker: PC widgets, a clean first run, factory reset and bringing data over from before the rename."""
from types import SimpleNamespace

from mcc.core import paths, sysstats, ui
from mcc.core.db import Database


def fake_app(db):
    return SimpleNamespace(db=db, pages={}, show_page=lambda *a: None, bring_up=lambda: None)


def test_pc_widgets_show_numbers(qapp, db, monkeypatch):
    from mcc.modules.cleaner import tiles
    monkeypatch.setattr(sysstats, "latest", lambda: {"cpu": 12.0, "gpu": 95.0, "ram": 75.0, "ram_used": 6.0,
                                                     "ram_total": 8.0, "down": 3 * 1024 ** 2, "up": 2048})
    monkeypatch.setattr(sysstats, "disk", lambda: (100.0, 500.0, 80.0))
    monkeypatch.setattr(sysstats, "power", lambda: {"battery": 12, "plugged": False, "charging": False,
                                                    "minutes_left": 75, "saver": True})
    made = {w["id"]: w["make"](fake_app(db)) for w in tiles.WIDGETS}
    assert made["pc.cpu"].big.text() == "12% busy" and made["pc.cpu"].ring.color == ui.LIME
    assert made["pc.gpu"].ring.color == ui.BAD and made["pc.gpu"].ring.label == "95%"
    assert made["pc.ram"].big.text() == "6.0 GB used" and made["pc.ram"].ring.color == ui.WARN
    assert made["pc.net"].down.text() == "↓ 3.0 MB/s" and "2 KB/s" in made["pc.net"].up.text()
    assert made["pc.disk"].big.text() == "100 GB free" and "500 GB" in made["pc.disk"].small.text()
    assert made["pc.power"].big.text() == "On battery" and made["pc.power"].small.text() == "1h 15m left, saver on"
    monkeypatch.setattr(sysstats, "power", lambda: {"battery": None, "plugged": True, "charging": False,
                                                    "minutes_left": None, "saver": False})
    made["pc.power"].refresh()
    assert made["pc.power"].big.text() == "Plugged in"
    monkeypatch.setattr(sysstats, "latest", lambda: 1 / 0)
    made["pc.cpu"].refresh()                                         # a failed reading never crashes the notch
    assert made["pc.cpu"].big.text() == "Not available"
    assert sysstats.size(2048) == "2.0 TB" and sysstats.size(120.4) == "120 GB"


def test_real_readings_have_the_right_shape():
    d = sysstats.disk()
    assert d is None or (d[0] <= d[1] and 0 <= d[2] <= 100)
    p = sysstats.power()
    assert set(p) == {"battery", "plugged", "charging", "minutes_left", "saver"}


def use_home(monkeypatch, tmp_path):
    monkeypatch.delenv("MCC_DATA", raising=False)
    monkeypatch.setattr(paths, "HOME_DIR", tmp_path / ".locker")
    monkeypatch.setattr(paths, "OLD_DATA", tmp_path / ".mos-command-center" / "data")
    return tmp_path / ".locker" / "data", tmp_path / ".mos-command-center" / "data"


def test_old_data_is_copied_once_and_never_moved(monkeypatch, tmp_path):
    new, old = use_home(monkeypatch, tmp_path)
    assert paths.prepare() is None and not new.exists()             # a brand new person: nothing to bring
    old.mkdir(parents=True)
    Database(old / "mcc.db").set("name", "Sam")
    (old / "mcc.log").write_text("old log")
    assert paths.prepare() == "copied"
    assert Database(new / "mcc.db").get("name") == "Sam" and not (new / "mcc.log").exists()
    assert (old / "mcc.db").exists()                                 # the old folder is left as it was
    assert paths.prepare() is None                                   # only once


def test_factory_reset_puts_data_aside(monkeypatch, tmp_path):
    new, _ = use_home(monkeypatch, tmp_path)
    new.mkdir(parents=True)
    (new / "mcc.db").write_text("my data")
    paths.ask_factory_reset()
    assert (paths.HOME_DIR / paths.RESET_FLAG).exists() and (new / "mcc.db").exists()   # nothing happens until restart
    assert paths.prepare() == "reset"
    backups = [p for p in paths.HOME_DIR.iterdir() if p.name.startswith("backup ")]
    assert len(backups) == 1 and (backups[0] / "mcc.db").read_text() == "my data"
    assert not new.exists() and not (paths.HOME_DIR / paths.RESET_FLAG).exists()


def test_factory_reset_button_asks_first(make_page, monkeypatch, tmp_path):
    from mcc.modules.settings import SettingsPage
    use_home(monkeypatch, tmp_path)
    page = make_page(SettingsPage)
    page.app.restart, quits = False, []
    page.app.quit = lambda: quits.append(1)
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: False)
    page.factory_reset()
    assert not quits and not (paths.HOME_DIR / paths.RESET_FLAG).exists()
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    page.factory_reset()
    assert quits and page.app.restart and (paths.HOME_DIR / paths.RESET_FLAG).exists()


def test_first_run_only_for_someone_new(qapp, db):
    from datetime import date, timedelta

    from PySide6.QtCore import QDate

    from mcc.core import profile
    from mcc.modules.settings import firstrun
    from mcc.modules.study import countdown
    assert firstrun.needed(db)
    d = firstrun.FirstRun(db)
    d.name.setText(" Sam ")
    d.subjects.setText("Maths, Art,, Maths")
    d.has_deadline.setChecked(True)
    d.save()
    assert "name" in d.msg.text() and not db.get("setup_done")          # the deadline needs a name
    d.deadline.setText("Summer exams")
    day = date.today() + timedelta(days=40)
    d.day.setDate(QDate(day.year, day.month, day.day))
    d.save()
    assert (profile.name(db), profile.subjects(db), db.get("setup_done")) == ("Sam", ["Maths", "Art"], True)
    assert [r["name"] for r in countdown.all_deadlines(db)] == ["Summer exams"]
    assert not firstrun.needed(db)
    other = Database(":memory:")
    other.set("name", "Already here")
    assert not firstrun.needed(other) and other.get("setup_done")        # people with data never see it
