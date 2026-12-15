"""Apps page, Lists & Notes, floating shape, PC stats in the pill, and the background colour."""
import pytest

from mcc.core import apps, notes, sysstats, ui
from mcc.modules.notch import logic


@pytest.fixture
def fake_apps(monkeypatch):
    found = [{"name": n, "id": f"id.{n}"} for n in ("Google Chrome", "Claude", "Spotify", "Steam")]
    monkeypatch.setattr(apps, "installed", lambda refresh=False: found)
    monkeypatch.setattr(apps, "icon_file", lambda app, size=64: None)
    return found


def test_old_layout_gets_apps_and_lists_pages_once(db):
    db.set(logic.KEY, {"pages": [{"name": "Main", "items": [{"s": "explorer"}, {"s": "snip"}, {"s": "calc"}]},
                                 {"name": "More", "items": [{"s": "claude"}, {"s": "lock"}]}]})
    cfg = logic.config(db)
    assert [p["name"] for p in cfg["pages"]] == ["Main", "Apps", "More", "Lists", "Snips", "Performance", "Music"]
    assert cfg["pages"][0]["items"][0] == {"s": "snip"} and cfg["pages"][2]["items"][0] == {"s": "lock"}
    every = [i for p in cfg["pages"] for i in p["items"]]
    assert not any(i.get("s") in logic.APP_DUPES for i in every)                # apps live on the Apps page
    assert all(i in every for i in logic.PERFORMANCE)                            # the PC numbers have their own page
    logic.delete_page(cfg, 1)
    logic.save(db, cfg)
    assert "apps" not in {logic.kind(p) for p in logic.config(db)["pages"]}       # deleting it is respected
    with pytest.raises(ValueError):
        logic.add(cfg, 2, {"s": "lock"})                                          # Lists holds lists only


def test_apps_list(db, fake_apps):
    mine = apps.mine(db)
    assert [a["name"] for a in mine][:3] == ["Google Chrome", "Claude", "Spotify"]
    assert "File Explorer" in [a["name"] for a in mine]                           # built-ins always work
    apps.add(db, fake_apps[3])
    with pytest.raises(ValueError):
        apps.add(db, fake_apps[3])
    apps.move(db, "id.Steam", -1)
    assert apps.mine(db)[-2]["name"] == "Steam"
    apps.remove(db, "id.Steam")
    assert "Steam" not in [a["name"] for a in apps.mine(db)]


def test_checklists_and_notes(db):
    lid = notes.checklists(db)[0]["id"]
    notes.add_item(db, lid, "  Revise   physics ")
    with pytest.raises(ValueError):
        notes.add_item(db, lid, "   ")
    item = notes.get_list(db, lid)["items"][0]
    assert item["text"] == "Revise physics"
    notes.toggle(db, lid, item["id"])
    assert notes.progress(notes.get_list(db, lid)) == (1, 1)
    notes.clear_done(db, lid)
    assert notes.get_list(db, lid)["items"] == []
    other = notes.new_list(db, "Shopping")
    notes.delete_list(db, other)
    nid = notes.save_note(db, "", "Bring the charger\nand the book")
    assert notes.get_note(db, nid)["title"] == "Bring the charger"
    notes.save_note(db, "Kit", "Bring the charger", nid)
    assert [n["title"] for n in notes.notes(db)] == ["Kit"]
    notes.delete_note(db, nid)
    assert notes.notes(db) == []


def test_pc_stats_read():
    s = sysstats.Stats()
    s.read()
    r = s.read()
    assert r["ram"] is not None and 0 < r["ram"] <= 100 and r["ram_total"] > 0
    assert sysstats.speed(1536) == "2 KB/s" and sysstats.speed(3 * 1024 ** 2) == "3.0 MB/s"


def make_notch(db):
    from mcc.modules.notch import window
    return window.Notch(type("A", (), {"db": db, "notify": lambda *a: None, "pages": {}})())


def test_notch_floats_shows_apps_and_lists_and_rotates_stats(qapp, db, fake_apps):
    from mcc.core import tiles
    from mcc.modules.notch import pages, window
    cfg = logic.config(db)
    cfg["style"] = "Floating"
    logic.save(db, cfg)
    n = make_notch(db)
    assert n.target().y() == window.FLOAT_GAP                                   # a gap above, like an island
    assert n.showing_stats and n.target().width() >= round(n.pill_h * 7.2)
    n.stat_now = {"cpu": 12.0, "gpu": None, "ram": 50.0, "ram_used": 4.0, "ram_total": 8.0, "down": 2048.0, "up": 0.0}
    seen = set()
    for i in range(4):
        n.stat_i = i
        seen.add(n.stat_html())
    assert len(seen) == 4 and any("CPU" in s for s in seen) and not any("GPU" in s for s in seen)
    assert isinstance(n.stack.widget(1), pages.AppsPanel) and isinstance(n.stack.widget(3), pages.ListsPanel)
    n.expand(); n.anim.stop(); n.setGeometry(n.target()); n.settled()
    n.go(1, animate=False)
    apps_h = n.target().height()
    n.stack.widget(1).remove(apps.mine(db)[0])                                  # fewer apps, same rows of 6
    assert n.target().height() <= apps_h
    lists = n.stack.widget(3)
    lid = lists.lid
    notes.add_item(db, lid, "Gym at 6")
    lists.draw()
    row = [w for w in lists.findChildren(pages.TaskRow)][0]
    row.click()                                                                 # click a task to tick it
    assert notes.progress(notes.get_list(db, lid)) == (1, 1)
    n.close()
    tiles.ALPHA[0] = 1.0


def test_background_colour_tints_and_resets_exactly(qapp):
    from PySide6.QtWidgets import QLabel
    start = (ui.BG, ui.PANEL, ui.TILE, ui.MUTED, ui.SEL, ui.BAD, ui.LIME)
    w = QLabel()
    w.setStyleSheet(f"background:{ui.PANEL};color:{ui.ACCENT};border:1px solid #4a2530;")
    try:
        ui.set_base("#2f9e5b", qapp)                                            # forest green
        assert ui.BG != start[0] and ui.QColor(ui.BG).hslHueF() == pytest.approx(ui.QColor("#2f9e5b").hslHueF(), abs=0.03)
        assert ui.QColor(ui.BG).lightnessF() == pytest.approx(ui.QColor(start[0]).lightnessF(), abs=0.01)
        assert (ui.BAD, ui.LIME) == start[5:] and ui.ACCENT in w.styleSheet() and "#4a2530" in w.styleSheet()
        assert ui.PANEL in w.styleSheet()
    finally:
        ui.set_base(ui.DEFAULT_BASE, qapp)
    assert (ui.BG, ui.PANEL, ui.TILE, ui.MUTED, ui.SEL, ui.BAD, ui.LIME) == start
    assert start[1] in w.styleSheet()


def test_lists_and_notes_page(qapp, db):
    from mcc.modules.notes import NotesPage
    page = NotesPage(type("A", (), {"db": db, "notch": None})())
    page.refresh()
    page.new_item.setText("Buy milk")
    page.add_item()
    assert page.items.count() == 1
    page.new_note()
    page.title.setText("Ideas")
    page.text.setPlainText("Make the notch float")
    page.save_note()
    assert page.note_list.count() == 1 and notes.notes(db)[0]["title"] == "Ideas"

def test_lists_and_notes_typed_in_the_notch(qapp, db, fake_apps):
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from mcc.core import tiles
    from mcc.modules.notch import pages
    n = make_notch(db)
    n.begin_typing = lambda w: setattr(n, "typing_in", w)        # on screen this lets the notch take the keyboard
    panel = n.stack.widget(3)
    assert isinstance(panel, pages.ListsPanel) and panel.dots.parent() is n.body
    check, notes_view = panel.checklist, panel.notes

    # a checklist, typed in its own box
    check.set_mode("new")
    check.box.setText("Shopping"); check.enter()
    assert notes.get_list(db, check.lid)["name"] == "Shopping"
    for words in ("Milk", "Eggs"):
        check.box.setText(words); check.enter()
    assert [i["text"] for i in notes.get_list(db, check.lid)["items"]] == ["Milk", "Eggs"]
    check.set_mode("edit", notes.get_list(db, check.lid)["items"][0])
    assert check.box.text() == "Milk"
    check.box.setText("Oat milk"); check.enter()
    assert notes.get_list(db, check.lid)["items"][0]["text"] == "Oat milk" and check.mode == "add"

    # the dots sit on the right edge on the Lists page only; scrolling them switches view,
    # scrolling the notch moves through the top tabs
    n.expand(); n.anim.stop(); n.setGeometry(n.target()); n.settled()
    n.go(3, animate=False)
    assert panel.dots.isVisible() and panel.dots.x() > n.body.width() - 14
    down = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                       Qt.NoScrollPhase, False)
    panel.dots.wheelEvent(down)
    assert panel.view == 1
    n.wheelEvent(down)                                               # notes is the last stop on Lists
    assert n.page == 4 and not panel.dots.isVisible()
    up = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120), Qt.NoButton, Qt.NoModifier,
                     Qt.NoScrollPhase, False)
    n.wheelEvent(up)
    assert n.page == 3 and panel.view == 1                           # back from Today lands on notes
    n.wheelEvent(up)
    assert n.page == 3 and panel.view == 0                           # then the checklist
    n.wheelEvent(up)
    assert n.page == 2                                               # then Shortcuts
    n.wheelEvent(down)
    assert n.page == 3 and panel.view == 0
    n.wheelEvent(down)
    assert n.page == 3 and panel.view == 1
    panel.show_view(1)

    # notes in tabs, like a browser
    notes_view.new_note()
    assert n.typing_in is notes_view.title
    notes_view.title.setText("Essay"); notes_view.body.setPlainText("Open with the poem"); notes_view.flush()
    first = notes_view.current()
    notes_view.new_note()
    notes_view.body.setPlainText("Gift ideas\nHeadphones"); notes_view.flush()
    second = notes_view.current()
    assert notes_view.open_ids() == [first, second] and notes.label(notes.get_note(db, second)) == "Gift ideas"
    notes_view.show_note(first)
    assert notes_view.title.text() == "Essay"
    notes_view.close_tab(first)                                      # closing keeps the note
    assert notes_view.open_ids() == [second] and notes.get_note(db, first)["title"] == "Essay"
    notes_view.new_note()
    blank = notes_view.current()
    notes_view.close_tab(blank)                                      # an empty tab leaves nothing behind
    assert blank not in [x["id"] for x in notes.notes(db, blank=True)]
    for nid in notes_view.open_ids():                                # close every tab: a blank one is always left,
        notes_view.close_tab(nid)                                    # like a browser, and the notes stay saved
    assert len(notes_view.open_ids()) == 1 and notes.is_blank(notes.get_note(db, notes_view.current()))
    assert notes_view.title.isVisible() or not n.isVisible()
    assert {x["title"] for x in notes.notes(db)} >= {"Essay"}
    n.close()
    tiles.ALPHA[0] = 1.0

def test_gym_taken_out_of_an_old_layout(db):
    from mcc.modules.notch import logic
    old = logic.config(db)
    old["v"] = 2
    old["pages"][-1]["items"].insert(1, {"w": "gym.week"})
    old["pages"][0]["items"].append({"s": "page.gym"})
    del old["pages"][3]                                              # someone who removed the Lists page keeps it removed
    db.set(logic.KEY, old)
    cfg = logic.config(db)
    items = [i for p in cfg["pages"] for i in p["items"]]
    assert {"w": "gym.week"} not in items and {"s": "page.gym"} not in items
    assert [p.get("kind") for p in cfg["pages"]].count("lists") == 0 and cfg["v"] == logic.VERSION
    assert db.get(logic.KEY)["v"] == logic.VERSION
