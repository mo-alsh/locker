"""Version 1.1: tidy notch pages, the Music page, and deadlines with days and hours."""
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

from mcc.core import media
from mcc.modules.notch import logic
from mcc.modules.study import countdown


def test_a_messy_version_4_layout_is_put_in_order(db):
    w = lambda *n: [{"w": x} for x in n]                       # noqa: E731
    s = lambda *n: [{"s": x} for x in n]                       # noqa: E731
    db.set(logic.KEY, {"v": 4, "pages": [
        {"name": "Main", "items": w("clock", "study.session", "timers", "study.deadline") + s("snip", "clipboard") + w("pc.cpu")},
        {"name": "Apps", "kind": "apps", "items": []},
        {"name": "Shortcuts", "items": s("snippingtool", "taskmgr", "desktop", "emoji", "lock", "undo", "redo", "selectall",
                                         "save") + w("pc.gpu") + s("taskview")},
        {"name": "Lists", "kind": "lists", "items": []},
        {"name": "Today", "items": w("study.today", "home.streaks", "study.pomodoro", "home.quote", "pc.ram", "pc.net")},
        {"name": "Snips", "items": s("snipsave", "snipsfolder") + w("pc.disk", "pc.power")
                                   + s("start", "mute", "play", "cut", "screenshot", "volup")},
    ]})
    cfg = logic.config(db)
    page = {p["name"]: p["items"] for p in cfg["pages"]}
    assert list(page) == ["Main", "Apps", "Shortcuts", "Lists", "Snips", "Performance", "Music"]
    assert page["Main"] == w("clock", "study.session", "timers", "study.deadline") + s("snip", "clipboard")
    assert page["Shortcuts"] == logic.SHORTCUTS                                   # the 1.1.4 set of shortcuts
    assert page["Snips"] == s("snipsave", "snipsfolder", "clipboard")
    assert page["Performance"] == w("pc.cpu", "pc.gpu", "pc.ram", "pc.net", "pc.disk", "pc.power")
    assert logic.config(db) == cfg and db.get(logic.KEY)["v"] == logic.VERSION        # saved, and only once
    logic.delete_page(cfg, 6)
    logic.save(db, cfg)
    assert "music" not in {logic.kind(p) for p in logic.config(db)["pages"]}         # deleting Music is respected


def test_app_names_and_times():
    assert media.app_name("chrome.exe") == "Chrome"
    assert media.app_name("Spotify.exe") == "Spotify"
    assert media.app_name("Microsoft.ZuneMusic_8wekyb3d8bbwe!Microsoft.ZuneMusic") == "Media Player"
    assert media.app_name("SomeNewPlayer.exe") == "Somenewplayer" and media.app_name(None) == ""
    assert media.clock(65) == "1:05" and media.clock(3725) == "1:02:05" and media.clock(-3) == "0:00"


class FakePlayer:
    def __init__(self):
        from PySide6.QtCore import QObject, Signal

        class S(QObject):
            changed = Signal(object)
        self.sig = S()
        self.changed, self.state, self.done = self.sig.changed, None, []

    def poll(self):
        pass

    def do(self, action, seconds=0):
        self.done.append((action, round(seconds)))


def test_music_page(qapp, db, monkeypatch):
    from mcc.modules.notch import music
    fake = FakePlayer()
    vol = {"pct": 40, "muted": False}
    monkeypatch.setattr(media, "player", lambda: fake)
    monkeypatch.setattr(media, "volume", lambda: (vol["pct"], vol["muted"]))
    monkeypatch.setattr(media, "set_volume", lambda p: vol.update(pct=p))
    monkeypatch.setattr(media, "set_mute", lambda m: vol.update(muted=m))
    panel = music.MusicPanel(SimpleNamespace(db=db, tile_h=100))
    assert panel.title.full == "Nothing playing" and not panel.seek.isEnabled()
    assert panel.vol.value() == 40 and panel.vol_l.text() == "40%"
    fake.changed.emit({"title": "Song", "artist": "Band", "album": "Album", "app": "Spotify", "playing": True,
                       "position": 30.0, "length": 200.0, "can_next": True, "can_previous": True, "can_seek": True,
                       "key": ("Song", "Band", "spotify"), "cover": None})
    assert panel.title.full == "Song" and panel.artist.full == "Band · Album"
    assert panel.app_line.full == "Playing in Spotify" and panel.play_b.toolTip() == "Pause"
    assert panel.len_l.text() == "3:20" and panel.pos_l.text() == "0:30" and panel.seek.value() == 150
    panel.play_b.click()
    panel.next_b.click()
    panel.prev_b.click()
    panel.back_b.click()
    panel.fwd_b.click()
    panel.seek.setValue(500)
    panel.seek_released()
    assert fake.done == [("toggle", 0), ("next", 0), ("previous", 0), ("seek", -10), ("seek", 10), ("seek", 70)]
    panel.vol.setValue(75)
    assert vol["pct"] == 75 and panel.vol_l.text() == "75%"
    panel.toggle_mute()
    assert vol["muted"] and panel.vol_l.text() == "Muted"
    assert panel.wanted_height() >= 196


def test_days_and_hours():
    now = datetime(2026, 12, 15, 10, 0)
    assert countdown.days_hours(datetime(2027, 1, 22, 9, 0), now) == "37 days 23 hours"
    assert countdown.days_hours(datetime(2026, 12, 16, 10, 0), now) == "1 day"
    assert countdown.days_hours(datetime(2026, 12, 15, 15, 20), now) == "5 hours 20 min"
    assert countdown.days_hours(datetime(2026, 12, 15, 11, 0), now) == "1 hour"
    assert countdown.days_hours(datetime(2026, 12, 15, 10, 12), now) == "12 min"
    assert countdown.days_hours(datetime(2026, 12, 15, 10, 0, 30), now) == "Now"


def test_deadlines_have_a_time(db):
    countdown.setup(db)
    db.execute("INSERT INTO deadlines(name, day) VALUES('Old style', ?)", ((date.today() + timedelta(3)).isoformat(),))
    countdown.save(db, "Essay", date.today() + timedelta(1), at=time(17, 30))
    rows = {r["name"]: r for r in countdown.all_deadlines(db)}
    assert countdown.when(rows["Essay"]).time() == time(17, 30)
    assert countdown.when(rows["Old style"]).time() == time(9, 0)                  # the default time
    assert [r["name"] for r in countdown.upcoming(db)] == ["Essay", "Old style"]


def test_deadline_widget_offers_to_add_one(qapp, db):
    from mcc.modules.study.tiles import DeadlineTile
    opened = []
    page = SimpleNamespace(add_deadline=lambda: opened.append("countdowns"))
    app = SimpleNamespace(db=db, pages={"study": page}, show_page=opened.append, bring_up=lambda: None)
    tile = DeadlineTile(app)
    assert not tile.add_b.isHidden() and tile.big.isHidden()                       # nobody's exams built in
    tile.add_b.click()
    assert opened == ["study", "countdowns"]
    countdown.save(db, "Science project", date.today() + timedelta(days=12), at=time(9, 0))
    tile.refresh()
    assert tile.add_b.isHidden() and tile.head.text() == "Science project"
    assert tile.big.text().startswith(("11 days", "12 days")) and "at 09:00" in tile.small.text()


def test_start_menu_becomes_the_text_extractor(db):
    db.set(logic.KEY, {"v": 5, "pages": [{"name": "Shortcuts", "items": [{"s": "lock"}, {"s": "start"}]},
                                         {"name": "More", "items": [{"s": "start"}]}]})
    page = {p["name"]: p["items"] for p in logic.config(db)["pages"]}
    assert page["Shortcuts"] == logic.SHORTCUTS and page["More"] == []         # an untouched page gets the new set
    fresh = logic.config(type(db)(":memory:"))
    shortcuts_page = next(p["items"] for p in fresh["pages"] if p["name"] == "Shortcuts")
    assert {"s": "textgrab"} in shortcuts_page and {"s": "start"} not in shortcuts_page


def test_text_extractor_copies_the_words(qapp, db, monkeypatch):
    from PySide6.QtGui import QColor, QGuiApplication, QImage
    from PySide6.QtTest import QTest

    from mcc.core import shortcuts, textgrab
    sent = []
    monkeypatch.setattr(shortcuts, "send", sent.append)
    sc = shortcuts.all_shortcuts(db)["textgrab"]
    assert sc["name"] == "Text extractor" and "copy the words" in shortcuts.describe(sc)
    g = textgrab.grabber()
    got = {"copied": [], "nothing": 0}
    g.copied.connect(got["copied"].append)
    g.nothing.connect(lambda: got.__setitem__("nothing", got["nothing"] + 1))

    async def fake_read(png):
        assert png.startswith(b"\x89PNG")
        return fake_read.answer
    monkeypatch.setattr(textgrab, "read_text", fake_read)

    def snip():
        img = QImage(200, 50, QImage.Format_RGB32)
        img.fill(QColor("white"))
        before = len(got["copied"]) + got["nothing"]
        QGuiApplication.clipboard().setImage(img)
        for _ in range(80):
            QTest.qWait(25)
            if len(got["copied"]) + got["nothing"] > before:
                break

    fake_read.answer = "Line one\nLine two"
    QGuiApplication.clipboard().setText("before")
    assert not g.waiting                                         # a picture copied normally is left alone
    shortcuts.run(sc)
    assert g.waiting and sent == [["win", "shift", "s"]]
    snip()
    assert got["copied"] == ["Line one\nLine two"] and QGuiApplication.clipboard().text() == "Line one\nLine two"
    fake_read.answer = ""
    shortcuts.run(sc)
    snip()
    assert got["nothing"] == 1


def test_new_shortcuts_page(db):
    from mcc.core import shortcuts
    scs = shortcuts.all_shortcuts(db)
    names = [scs[i["s"]]["name"] for i in logic.SHORTCUTS]
    assert names == ["Task Manager", "Show desktop", "Lock PC", "Task view",
                     "Screen record", "Record last 30 seconds", "Reopen closed tab", "Emoji",
                     "Quick settings", "Text extractor", "Snap window left", "Snap window right"]
    assert [scs[s]["keys"] for s in ("screenrecord", "record30", "reopentab", "quicksettings", "snapleft", "snapright")] == [
        ["win", "alt", "r"], ["win", "alt", "g"], ["ctrl", "shift", "t"], ["win", "a"], ["win", "left"], ["win", "right"]]
    assert logic.fits(logic.SHORTCUTS) and logic.spaces_used(logic.SHORTCUTS) == 12
    mine = [{"s": "lock"}, {"s": "c1234"}]                          # a page you changed yourself is left alone
    db.set(logic.KEY, {"v": 6, "pages": [{"name": "Shortcuts", "items": mine}]})
    assert logic.config(db)["pages"][0]["items"] == mine


def test_arabic_lines_are_put_in_reading_order():
    from mcc.core.textgrab import merge, reading_order
    assert reading_order(["العامة", "المكتبة", "في", "مرحبا"]) == ["مرحبا", "في", "المكتبة", "العامة"]
    assert reading_order(["الآن", "Google", "Chrome", "افتح"]) == ["افتح", "Google", "Chrome", "الآن"]
    assert reading_order(["The", "word", "بكم", "مرحبا", "means", "welcome"]) == ["The", "word", "مرحبا", "بكم", "means", "welcome"]
    english = [(0, 0, 90, 10, ["Second", "line:", "42"]), (0, 20, 90, 30, ["G", "Is-Jl"])]
    arabic = [(0, 0, 90, 10, ["Second", ":line", "42"]), (0, 20, 90, 30, ["بكم", "مرحبا"])]
    assert merge(english, arabic) == "Second line: 42\nمرحبا بكم"          # each line from the reader that knows it
    assert merge(english[:1], arabic[:1]) == "Second line: 42"            # no Arabic: just as before
    assert merge(english[:1], []) == "Second line: 42"                    # Arabic not installed
    assert merge(english, arabic[1:]) == "Second line: 42\nمرحبا بكم"      # a line only the English reader noticed
