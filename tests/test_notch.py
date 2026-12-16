import pytest
from PySide6.QtCore import Qt

from mcc.core import registry, shortcuts, timers
from mcc.core.tiles import Tile
from mcc.modules.notch import NotchPage, logic


def test_layout_places_widgets_two_wide():
    items = [{"w": "a"}, {"s": "x"}, {"w": "b"}, {"s": "y"}, {"s": "z"}]
    placed, over = logic.place(items)
    # a takes cols 0-1, x col 2, b does not fit in col 3 so it starts row 1.
    assert [(r, c, s) for _, r, c, s in placed] == [(0, 0, 2), (0, 2, 1), (1, 0, 2), (1, 2, 1), (1, 3, 1)]
    assert over == [] and logic.rows_used(items) == 2
    full = [{"w": str(i)} for i in range(6)]
    assert logic.fits(full) and not logic.fits(full + [{"s": "x"}])
    assert logic.spaces_used(items) == 7


def test_default_layout_fits_and_everything_exists(db):
    widgets, scs = registry.widgets(), shortcuts.all_shortcuts(db)
    cfg = logic.config(db)
    assert [p["name"] for p in cfg["pages"]] == ["Main", "Apps", "Shortcuts", "Lists", "Snips", "Performance", "Music"]
    assert [logic.kind(p) for p in cfg["pages"]] == [None, "apps", None, "lists", None, None, "music"]
    for p in cfg["pages"]:
        assert logic.fits(p["items"]), p["name"]
        for it in p["items"]:
            assert (it["w"] in widgets) if "w" in it else (it["s"] in scs), it
    # Widgets come from every part of Locker.
    assert {w["module_id"] for w in widgets.values()} >= {"home", "study", "cleaner", "notch"}
    assert not any(k.startswith(("gym.", "arabic.")) for k in widgets)
    page = {p["name"]: p["items"] for p in cfg["pages"]}            # one kind of thing per page
    assert all("s" in i for i in page["Shortcuts"]) and page["Snips"] == logic.SNIPS
    assert page["Performance"] == logic.PERFORMANCE
    assert not any(i.get("w", "").startswith("pc.") for n, items in page.items() if n != "Performance" for i in items)


def test_editing_pages(db):
    cfg = logic.config(db)
    with pytest.raises(ValueError):
        logic.add(cfg, 0, {"s": "snip"})                          # already there
    with pytest.raises(ValueError):
        logic.add(cfg, 0, {"w": "home.quote"})                    # Main is full
    i = logic.add_anywhere(cfg, {"w": "home.quote"})              # Main is full: a Pinned page, never Snips
    assert i == 7 and cfg["pages"][i]["name"] == "Pinned" and logic.SNIPS == cfg["pages"][4]["items"]
    assert logic.add_anywhere(cfg, {"w": "home.quote"}) == 7      # already there
    for w in ("study.today", "study.pomodoro", "home.streaks", "study.session"):
        assert logic.add_anywhere(cfg, {"w": w}) == (7 if w != "study.session" else 0)   # the timer is on Main
    assert logic.add_anywhere(cfg, {"s": "lock"}, prefer=4) == 2   # already on Shortcuts
    assert logic.add_anywhere(cfg, {"s": "mute"}, prefer=4) == 4   # the page you are looking at, if it has room
    for w in ("cleaner.downloads", "x1"):
        assert logic.add_anywhere(cfg, {"w": w}) == 7               # Pinned is now full
    i = logic.add_anywhere(cfg, {"w": "x2"})
    assert cfg["pages"][i]["name"] == "Pinned 2"                  # the first Pinned page is full
    assert logic.add_anywhere(cfg, {"s": "notepad"}, prefer=i) == i
    assert logic.move(cfg, i, 1, -1) == 0
    logic.rename_page(cfg, i, "  Extra  ")
    assert cfg["pages"][i]["name"] == "Extra"
    with pytest.raises(ValueError):
        logic.rename_page(cfg, i, " ")
    logic.remove_everywhere(cfg, {"s": "snip"})
    assert {"s": "snip"} not in cfg["pages"][0]["items"]
    logic.save(db, cfg)
    assert logic.config(db)["pages"][i]["name"] == "Extra"
    for _ in range(len(cfg["pages"]) - 1):
        logic.delete_page(cfg, 0)
    with pytest.raises(ValueError):
        logic.delete_page(cfg, 0)


def test_move_checks_the_page_still_fits(db):
    cfg = logic.config(db)
    cfg["pages"] = [{"name": "A", "items": [{"s": "a"}, {"s": "b"}, {"w": "c"}, {"s": "d"}, {"s": "e"},
                                            {"w": "f"}, {"w": "g"}, {"w": "h"}]}]
    assert logic.fits(cfg["pages"][0]["items"])
    with pytest.raises(ValueError):
        logic.move(cfg, 0, 2, 1)              # widget c would no longer fit beside 3 shortcuts
    assert cfg["pages"][0]["items"][2] == {"w": "c"}
    assert logic.move(cfg, 0, 0, 1) == 1


class FakeApp:
    def __init__(self, db):
        self.db, self.pages, self.notes, self.shown = db, {}, [], []

    def notify(self, *a):
        self.notes.append(a)

    def show_page(self, p):
        self.shown.append(p)

    def bring_up(self):
        pass


def test_every_widget_builds_and_refreshes(qapp, db):
    for wid, spec in registry.widgets().items():
        tile = spec["make"](FakeApp(db))
        assert isinstance(tile, Tile), wid
        tile.refresh()


def test_study_widget_controls_the_real_session(qapp, db, make_page):
    from mcc.modules.study import StudyPage
    from mcc.modules.study.tiles import SessionTile
    page = make_page(StudyPage)
    app = FakeApp(db)
    app.pages["study"] = page
    tile = SessionTile(app)
    tile.set_subject("Maths")
    assert tile.subj.text().startswith("Maths") and db.get("session_subject") == "Maths"
    tile.start()
    tile.set_subject("Biology")                                  # changing subject mid-session
    assert page.session.watch.subject == "Biology"
    assert page.session.watch.running and tile.time.text() == "0:00"
    page.session.watch.seconds = 125
    tile.refresh()
    assert tile.time.text() == "2:05"
    tile.pause()
    assert not page.session.watch.running
    tile.finish()
    assert db.value("SELECT minutes FROM study_sessions") == 2.1
    assert app.notes


def test_notch_window(qapp, db, monkeypatch):
    from mcc.modules.notch.window import Notch
    timers.add(db, 90, "Tea")
    app = FakeApp(db)
    n = Notch(app)
    from mcc.core import icons
    clock_icon = icons.GLYPHS["timer"]
    assert n.isVisible() and n.height() == 30 and clock_icon in n.pill.text()
    assert clock_icon in n.live.text() and "</span> 1:" in n.live.text()   # also shown while open
    assert n.stack.count() == 7 and len(n.tab_buttons()) == 7
    n.expand()
    n.anim.stop()
    n.setGeometry(n.target())
    assert n.expanded and n.height() > 300 and n.width() == 640
    cfg = logic.config(db)
    cfg["size"] = 130
    logic.save(db, cfg)
    n.reload()
    n.anim.stop()
    n.setGeometry(n.target())
    assert n.width() == 832 and n.tile_h == 130
    n.collapse()
    n.anim.stop()
    cfg["pill_size"] = 150
    logic.save(db, cfg)
    n.reload()
    assert n.height() == 45 and "font-size:20px" in n.pill.styleSheet()
    n.go(1)
    assert n.page == 1
    ran = []
    monkeypatch.setattr(shortcuts, "run", lambda sc, a=None: ran.append(sc["id"]))
    n._run(shortcuts.all_shortcuts(db)["snip"])
    assert ran == ["snip"]
    n.collapse()
    assert not n.expanded
    cfg = logic.config(db)
    cfg["enabled"] = False
    logic.save(db, cfg)
    n.reload()
    assert not n.isVisible()
    n.close()


def test_customise_page(qapp, db, make_page):
    page = make_page(NotchPage)
    lay, sc = page.layout_tab, page.shortcuts_tab
    assert lay.editor.tabs.count() == 7 and lay.editor.grid.count() == 8      # Main is full: 8 tiles, no ＋
    lay.pick_page(2)
    lay.add({"w": "cleaner.downloads"})
    assert "full" in lay.msg.text()
    lay.pick_page(0)
    lay.select(7)
    lay.remove()
    assert {"s": "clipboard"} not in logic.config(db)["pages"][0]["items"]
    assert lay.editor.grid.count() == 8                           # 7 tiles and one ＋ space
    lay.size.setValue(120)
    lay.save_size()
    assert logic.config(db)["size"] == 120 and lay.size_label.text() == "120%"
    lay.pill_size.setValue(80)
    lay.save_settings()
    assert logic.config(db)["pill_size"] == 80 and lay.pill_label.text() == "80%"
    lay.select(4)
    lay.move(1)
    assert logic.config(db)["pages"][0]["items"][5] == {"s": "snip"}

    sc.name.setText("Bold")
    sc.kind.setCurrentIndex(0)
    sc.mod_boxes["ctrl"].setChecked(True)
    sc.key.setCurrentIndex(sc.key.findData("b"))
    sc.save()
    mine = [s for s in shortcuts.all_shortcuts(db).values() if not s["builtin"]]
    assert mine[0]["keys"] == ["ctrl", "b"]
    sc.pin()
    assert {"s": mine[0]["id"]} in logic.config(db)["pages"][0]["items"]
    sc.list.setCurrentRow(sc.list.count() - 1)
    sc.edit()
    assert sc.editing == mine[0]["id"] and sc.name.text() == "Bold"

    page.timers_tab.quick(5)
    assert timers.active(db)[0]["length"] == 300


def test_symbol_picker_fills_the_icon_box(make_page):
    from mcc.modules.notch import NotchPage
    from mcc.modules.notch.symbols import GROUPS
    page = make_page(NotchPage)
    sc = page.shortcuts_tab
    assert sum(len(s.split()) for s in GROUPS.values()) > 100
    sc.icon.picker.picked.emit("@robot")
    assert sc.icon.value() == "@robot"
    assert "claude" in sc.scs and sc.scs["claude"]["target"].startswith("shell:AppsFolder")


def test_built_in_tiles_can_be_renamed_and_reset(make_page, db, monkeypatch):
    from mcc.core import registry
    from mcc.modules.notch import NotchPage, editor
    shortcuts.relabel(db, "s:claude", "Ask Claude", "🤖", "Claude", "✳️")
    s = shortcuts.all_shortcuts(db)["claude"]
    assert (s["name"], s["icon"], s["default_name"]) == ("Ask Claude", "🤖", "Claude")
    shortcuts.relabel(db, "w:clock", "My clock", "", "Clock and date", "🕒")
    w = registry.widgets(db)["clock"]
    assert w["title"] == "My clock" and w["default_title"] == "Clock and date"
    shortcuts.relabel(db, "s:claude", "Claude", "✳️", "Claude", "✳️")   # back to default
    assert "s:claude" not in shortcuts.labels(db)

    page = make_page(NotchPage)
    lay = page.layout_tab

    class Fake:
        def __init__(self, *a):
            pass

        def exec(self):
            return True

        def values(self):
            return "Grab it", "🪄"
    monkeypatch.setattr(editor, "RenameDialog", Fake)
    lay.select(lay.items().index({"s": "snip"}))
    lay.rename_item()
    assert shortcuts.all_shortcuts(db)["snip"]["name"] == "Grab it"
    assert any(getattr(lay.editor.grid.itemAt(i).widget(), "name", "") == "Grab it" for i in range(lay.editor.grid.count()))


def test_add_picker_lists_by_category_and_searches(make_page, db):
    from mcc.modules.notch import NotchPage
    from mcc.modules.notch.editor import AddPicker
    lay = make_page(NotchPage).layout_tab
    p = AddPicker(None, lay.widgets, lay.scs, lay.items())
    everything = p.items.count()
    assert everything > 30
    p.search.setText("copy")
    names = [p.items.item(i).text() for i in range(p.items.count())]
    assert "Copy" in names and len(names) < 5
    copy = next(p.items.item(i) for i in range(p.items.count()) if p.items.item(i).text() == "Copy")
    assert not copy.flags() & Qt.ItemIsEnabled                     # Copy is already on Main
    p.search.setText("")
    row = next(i for i in range(p.cats.count()) if p.cats.item(i).data(Qt.UserRole) == "Media")
    p.cats.setCurrentRow(row)
    media = [p.items.item(i).text() for i in range(p.items.count())]
    assert "Mute" in media and "Copy" not in media
    snip = next(p.items.item(i) for i in range(p.items.count()) if p.items.item(i).text() == "Mute")
    p.pick(snip)
    assert p.chosen == {"s": "mute"}


def test_every_built_in_icon_is_a_real_line_icon(db):
    from mcc.core import icons, registry
    for s in shortcuts.all_shortcuts(db).values():
        assert icons.is_glyph(s["icon"]), s["id"]
    for w in registry.widgets(db).values():
        assert icons.is_glyph(w["icon"]), w["id"]


def test_shortcut_shows_its_name_after_hovering(qapp, db):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QEnterEvent
    from mcc.modules.notch import window
    sc = shortcuts.all_shortcuts(db)["lock"]
    b = window.ShortcutButton(sc, lambda s: None)
    b.resize(100, 80)
    b.show()
    assert b.wait.interval() == 750
    b.enterEvent(QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
    assert b.wait.isActive()
    b.wait.timeout.emit()                                         # 0.75 seconds later
    tip = window.hover_tip()
    assert tip.isVisible() and "Lock PC" in tip.text()
    b.leaveEvent(QEvent(QEvent.Leave))
    assert not tip.isVisible() and not b.wait.isActive()
    b.close()


def test_opacity_slider_makes_the_notch_see_through(qapp, db):
    from mcc.modules.notch import logic, window
    assert logic.config(db)["opacity"] == 87
    cfg = logic.config(db)
    cfg["opacity"] = 5
    logic.save(db, cfg)
    assert logic.config(db)["opacity"] == logic.OPACITY_MIN            # never fully invisible
    solid, clear = window.style(100), window.style(40)
    assert "rgba(36, 33, 45, 255)" in solid and "rgba(36, 33, 45, 102)" in clear
    from mcc.core import tiles
    n = window.Notch(type("A", (), {"db": db, "notify": lambda *a: None})())
    assert tiles.ALPHA[0] == logic.OPACITY_MIN / 100                    # tiles paint at that level
    n.close()
    tiles.ALPHA[0] = 1.0


def test_theme_colour_changes_everything_and_can_be_reset(qapp, db):
    from PySide6.QtWidgets import QLabel
    from mcc.core import ui
    from mcc.modules.notch import window, editor
    start = ui.ACCENT
    w = QLabel("x")
    w.setStyleSheet(f"color:{ui.ACCENT};")
    try:
        assert ui.set_accent("#3b82f6", qapp) == "#3b82f6"
        assert ui.ACCENT == "#3b82f6" and "#3b82f6" in ui.style() and start not in ui.style()
        assert "#3b82f6" in w.styleSheet()                               # open windows change too
        assert "#3b82f6" in editor.EDITOR_STYLE and start not in editor.EDITOR_STYLE
        assert ui.set_accent("#100020", qapp) != "#100020"                     # too dark is lightened
    finally:
        ui.set_accent(start, qapp)
    assert ui.ACCENT == start and start in w.styleSheet()


def test_settings_swatches_set_the_theme_colour(qapp, db):
    from mcc.core import ui
    from mcc.modules.settings import SettingsPage
    class FakeApp:
        def __init__(self):
            self.db = db
        def set_accent(self, c):
            return ui.set_accent(c, qapp)
        def quit(self):
            pass
    start = ui.ACCENT
    page = SettingsPage(FakeApp())
    try:
        blue = [b for b in page.swatches if b.toolTip() == "Blue"][0]
        blue.click()
        assert ui.ACCENT == "#3b82f6"
        assert "3px solid #ffffff" in blue.styleSheet()
        violet = [b for b in page.swatches if b.toolTip() == "Violet"][0]
        assert "#8B5CF6" in violet.styleSheet()                          # swatches keep their own colour
    finally:
        ui.set_accent(start, qapp)


def test_pill_can_be_hidden_but_still_opens(qapp, db):
    from mcc.modules.notch import logic, window
    from mcc.core import tiles
    assert logic.config(db)["show_pill"] is True
    cfg = logic.config(db); cfg["show_pill"] = False; logic.save(db, cfg)
    n = window.Notch(type("A", (), {"db": db, "notify": lambda *a: None})())
    r = n.target()
    assert r.height() == window.HIDDEN_H and r.width() >= 180            # an invisible strip to hover
    assert not n.pill.isVisible()
    n.flash, n.flash_left = "Snip saved", 4                              # alerts still show
    assert not n.pill_hidden() and n.target().height() == n.pill_h
    n.flash_left = 0
    n.expand(); n.anim.stop(); n.setGeometry(n.target()); n.settled()
    assert n.expanded and n.target().height() > n.pill_h                # it still opens
    n.close()
    tiles.ALPHA[0] = 1.0
