import pytest

from mcc.core import shortcuts, timers


def test_keys_are_cleaned_and_checked():
    assert shortcuts.parse("Win + Shift + S") == ["win", "shift", "s"]
    assert shortcuts.check_keys(["s", "Shift", "control"]) == ["ctrl", "shift", "s"]
    assert shortcuts.parse("ctrl+c") == ["ctrl", "c"]
    assert shortcuts.parse("Ctrl + Shift + Esc") == ["ctrl", "shift", "esc"]
    assert shortcuts.check_keys(["win"]) == ["win"]
    assert shortcuts.check_keys(["volumeup"]) == ["volumeup"]
    for bad in (["ctrl", "shift"], ["ctrl", "a", "b"], ["ctrl", "nokey"], []):
        with pytest.raises(ValueError):
            shortcuts.check_keys(bad)
    assert shortcuts.keys_text(["ctrl", "shift", "esc"]) == "Ctrl + Shift + Esc"


def test_modifier_order_is_win_ctrl_shift_alt():
    assert shortcuts.check_keys(["s", "shift", "win"]) == ["win", "shift", "s"]
    assert shortcuts.check_keys(["alt", "ctrl", "delete"]) == ["ctrl", "alt", "delete"]


def test_key_events_press_then_release_in_reverse():
    ev = shortcuts.events(["win", "shift", "s"])
    assert [vk for vk, _ in ev] == [0x5B, 0xA0, 0x53, 0x53, 0xA0, 0x5B]
    assert ev[0][1] == shortcuts.EXTENDED                      # the Win key is "extended"
    assert all(f & shortcuts.KEYUP for _, f in ev[3:])
    assert not any(f & shortcuts.KEYUP for _, f in ev[:3])


def test_presets_and_page_shortcuts(db):
    every = shortcuts.all_shortcuts(db)
    assert every["snip"]["keys"] == ["win", "shift", "s"]
    assert every["copy"]["keys"] == ["ctrl", "c"] and every["paste"]["keys"] == ["ctrl", "v"]
    assert every["page.study"]["kind"] == "page"
    for p in shortcuts.PRESETS:
        if p[3] == "keys":
            shortcuts.check_keys(p[4])                           # every built-in combination is valid
    assert len({p[0] for p in shortcuts.PRESETS}) == len(shortcuts.PRESETS)


def test_custom_shortcuts(db):
    sid = shortcuts.save_custom(db, "  My   copy ", "", "keys", ["c", "ctrl"])
    s = shortcuts.all_shortcuts(db)[sid]
    assert s["name"] == "My copy" and s["keys"] == ["ctrl", "c"] and s["icon"] == "@star" and not s["builtin"]
    shortcuts.save_custom(db, "YouTube", "▶", "open", "youtube.com", sid)
    s = shortcuts.all_shortcuts(db)[sid]
    assert s["kind"] == "open" and s["target"] == "youtube.com" and "keys" not in s
    with pytest.raises(ValueError):
        shortcuts.save_custom(db, "", "", "keys", ["ctrl", "c"])
    with pytest.raises(ValueError):
        shortcuts.save_custom(db, "x", "", "open", "  ")
    with pytest.raises(ValueError):
        shortcuts.save_custom(db, "x", "", "page", "nope")
    with pytest.raises(ValueError):
        shortcuts.save_custom(db, "x", "", "keys", ["ctrl"], "missing-id")
    shortcuts.save_custom(db, "Notes", "", "page", "notes")
    shortcuts.delete_custom(db, sid)
    assert sid not in shortcuts.all_shortcuts(db)
    assert len(db.get(shortcuts.CUSTOM)) == 1


def test_open_targets():
    assert shortcuts.resolve("youtube.com") == "https://youtube.com"
    assert shortcuts.resolve("www.bbc.com/news") == "https://www.bbc.com/news"
    assert shortcuts.resolve("https://example.com") == "https://example.com"
    assert shortcuts.resolve("calc.exe") == "calc.exe"
    assert shortcuts.resolve("notepad") == "notepad"
    assert shortcuts.resolve(r"C:\Users\me\notes.pdf") == r"C:\Users\me\notes.pdf"


def test_run_sends_keys_and_opens(monkeypatch):
    sent, opened = [], []
    monkeypatch.setattr(shortcuts, "send", sent.append)
    monkeypatch.setattr(shortcuts.os, "startfile", opened.append)
    shortcuts.run({"kind": "keys", "keys": ["ctrl", "c"]})
    shortcuts.run({"kind": "open", "target": "youtube.com"})
    assert sent == [["ctrl", "c"]] and opened == ["https://youtube.com"]

    class App:
        def __init__(self):
            self.calls = []

        def show_page(self, p):
            self.calls.append(p)

        def bring_up(self):
            self.calls.append("up")
    app = App()
    shortcuts.run({"kind": "page", "target": "notes"}, app)
    assert app.calls == ["notes", "up"]


def test_timers(db):
    t = timers.add(db, 300, "  Pasta ", now=1000)
    timers.add(db, 60, now=1000)
    assert [x["label"] for x in timers.active(db)] == ["1:00 timer", "Pasta"]
    assert t["end"] == 1300
    assert timers.pop_due(db, now=1100)[0]["label"] == "1:00 timer"
    assert [x["label"] for x in timers.active(db)] == ["Pasta"]
    timers.cancel(db, t["id"])
    assert timers.active(db) == []
    for bad in (0, 24 * 3600 + 1):
        with pytest.raises(ValueError):
            timers.add(db, bad)
    assert timers.clock(65) == "1:05" and timers.clock(3725) == "1:02:05" and timers.clock(-3) == "0:00"


def test_snip_and_save_saves_the_next_clipboard_picture(qapp, tmp_path, monkeypatch):
    from datetime import datetime
    from PySide6.QtGui import QColor, QGuiApplication, QImage
    from mcc.core import snips
    monkeypatch.setattr(snips, "folder", lambda: tmp_path)
    when = datetime(2026, 12, 14, 9, 5, 7)
    assert snips.new_path(tmp_path, when).name == "Snip 2026-12-14 09-05-07.png"
    s = snips.Saver()
    got = []
    s.saved.connect(got.append)
    img = QImage(20, 10, QImage.Format_RGB32)
    img.fill(QColor("red"))
    QGuiApplication.clipboard().setImage(img)         # not waiting: ignored
    qapp.processEvents()
    assert got == []
    s.start()
    QGuiApplication.clipboard().setText("just text")  # text: still waiting
    qapp.processEvents()
    assert got == [] and s.waiting
    QGuiApplication.clipboard().setImage(img)
    qapp.processEvents()
    assert len(got) == 1 and not s.waiting
    assert QImage(got[0]).size() == img.size()

    class NoCustom:
        def get(self, key, default=None):
            return default
    sc = shortcuts.all_shortcuts(NoCustom())
    assert sc["snipsave"]["kind"] == "snipsave" and "Snips" in shortcuts.describe(sc["snipsave"])


def test_long_icon_names_are_kept_whole(db):
    from mcc.core import icons
    shortcuts.relabel(db, "s:claude", "Claude", "@chip", "Claude", "@chat")
    s = shortcuts.all_shortcuts(db)["claude"]
    assert s["icon"] == "@chip" and icons.is_glyph(s["icon"])
    assert icons.glyph("@chi") == icons.GLYPHS["chip"]           # one saved cut short still shows
    assert icons.clean("🚀🚀🚀🚀🚀") == "🚀🚀🚀🚀"
    sid = shortcuts.save_custom(db, "Calc", "@calculator", "open", "calc.exe")
    assert shortcuts.all_shortcuts(db)[sid]["icon"] == "@calculator"
