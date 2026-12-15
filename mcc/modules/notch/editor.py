"""The Notch layout tab: a copy of the real notch you can click to edit,
and a tidy window for adding widgets and shortcuts."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListView, QListWidget, QListWidgetItem, QMenu, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from ...core import icons, registry, shortcuts, ui
from . import logic
from .symbols import RenameDialog
from .window import STYLE, TILE_BG, TILE_LINE

CELL_H = 84
EDITOR_STYLE = STYLE + f"""
#editor {{ background: {ui.NOTCH_BG}; border: 1px solid #241f33; border-radius: 22px; }}
QPushButton#cell {{ background: {TILE_BG}; border: 1px solid {TILE_LINE}; border-radius: 18px; padding: 0;
    min-height: {CELL_H - 2}px; }}
QPushButton#cell:hover {{ border-color: #3a3449; }}
QPushButton#cell:checked {{ border: 2px solid {ui.ACCENT}; background: {ui.SEL2}; }}
QPushButton#empty {{ background: transparent; border: 1px dashed #2f2a3d; border-radius: 18px; color: #5d5670;
    min-height: {CELL_H - 2}px; }}
QPushButton#empty:hover {{ border-color: {ui.ACCENT}; color: {ui.TEXT}; }}
"""

PICKER_STYLE = f"""
QDialog {{ background: {ui.BG}; }}
QListWidget#cats {{ background: transparent; border: none; padding: 0; outline: 0; }}
QListWidget#cats::item {{ padding: 8px 12px; border-radius: 10px; color: {ui.MUTED}; margin: 1px 0; }}
QListWidget#cats::item:hover {{ background: {ui.PANEL2}; color: {ui.TEXT}; }}
QListWidget#cats::item:selected {{ background: {ui.SEL}; color: {ui.TEXT}; }}
QListWidget#cats::item:disabled {{ color: #5d5670; font-size: 12px; padding: 14px 12px 4px 12px; background: transparent; }}
QListWidget#items {{ background: transparent; border: none; outline: 0; }}
QListWidget#items::item {{ background: {TILE_BG}; border: 1px solid {TILE_LINE}; border-radius: 16px; margin: 5px;
    padding: 6px; color: {ui.TEXT}; }}
QListWidget#items::item:hover {{ border-color: {ui.ACCENT}; background: {ui.SEL2}; }}
QListWidget#items::item:disabled {{ color: #5d5670; }}
QLineEdit#search {{ background: {ui.PANEL}; border: 1px solid {ui.LINE}; border-radius: 12px; padding: 9px 12px; }}
"""

MEDIA_KEYS = {"volumeup", "volumedown", "mute", "playpause", "nexttrack", "prevtrack"}


def item_info(item, widgets, scs):
    """(icon, name, tip, is_widget) for something on a page."""
    if "w" in item:
        w = widgets.get(item["w"])
        return (w["icon"], w["title"], f"Widget from {w['module']}", True) if w else ("@info", "Missing widget", "", True)
    s = scs.get(item["s"])
    return (s["icon"], s["name"], shortcuts.describe(s), False) if s else ("@info", "Missing shortcut", "", False)


class Cell(QPushButton):
    """One tile in the editor, drawn like the real notch tile."""

    def __init__(self, icon, name, wide):
        super().__init__()
        self.setObjectName("cell")
        self.name = name
        l = QVBoxLayout(self)
        if wide:                                         # a widget: icon and name at the top left
            l.setContentsMargins(14, 10, 14, 10)
            top = QHBoxLayout()
            top.setSpacing(6)
            top.addWidget(icons.label(icon, 13, ui.MUTED))
            title = QLabel(name)
            title.setStyleSheet(f"font-size:12px;color:{ui.MUTED};background:transparent;")
            top.addWidget(title)
            top.addStretch()
            l.addLayout(top)
            l.addStretch()
            hint = QLabel("Widget")
            hint.setStyleSheet("font-size:11px;color:{ui.FAINT2};background:transparent;")
            l.addWidget(hint)
        else:                                            # a shortcut: the symbol, name underneath
            l.setContentsMargins(4, 8, 4, 8)
            l.setSpacing(2)
            l.addWidget(icons.label(icon, 24))
            title = QLabel(name)
            title.setAlignment(Qt.AlignCenter)
            title.setStyleSheet(f"font-size:11px;color:{ui.MUTED};background:transparent;")
            l.addWidget(title)
        for w in self.findChildren(QLabel):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)


class PageEditor(QFrame):
    """Looks like the open notch. Click a page name, click a tile to pick it, click ＋ to add."""

    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.setObjectName("editor")
        self.setStyleSheet(EDITOR_STYLE)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 12)
        v.setSpacing(8)
        head = QHBoxLayout()
        self.tabs = QHBoxLayout()
        self.tabs.setSpacing(2)
        head.addLayout(self.tabs)
        new = QPushButton(icons.glyph("@add"))
        new.setObjectName("gear")
        new.setFont(icons.font(12))
        new.setFixedSize(26, 24)
        new.setToolTip("New page")
        new.setCursor(Qt.PointingHandCursor)
        new.clicked.connect(tab.new_page)
        head.addWidget(new)
        head.addStretch()
        more = QPushButton(icons.glyph("@settings"))
        more.setObjectName("gear")
        more.setFont(icons.font(13))
        more.setFixedSize(26, 24)
        more.setToolTip("Page options: rename, move, delete")
        more.setCursor(Qt.PointingHandCursor)
        more.clicked.connect(lambda: tab.page_menu(more))
        head.addWidget(more)
        v.addLayout(head)
        self.grid = QGridLayout()
        self.grid.setSpacing(8)
        for c in range(logic.COLS):
            self.grid.setColumnStretch(c, 1)
        v.addLayout(self.grid)

    def render(self, cfg, page, selected, widgets, scs):
        ui.clear(self.tabs)
        for i, p in enumerate(cfg["pages"]):
            b = QPushButton(p["name"])
            b.setObjectName("tab")
            b.setCheckable(True)
            b.setChecked(i == page)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip("Double-click to rename")
            b.clicked.connect(lambda _=0, i=i: self.tab.pick_page(i))
            b.mouseDoubleClickEvent = lambda e, i=i: (self.tab.pick_page(i), self.tab.rename())
            self.tabs.addWidget(b)
        ui.clear(self.grid)
        kind = logic.kind(cfg["pages"][page])
        if kind:
            what = {"apps": "your apps with their own icons. Open the notch and use Add and Edit on that page, "
                            "or right-click an app to move or remove it.",
                    "lists": "your checklist and newest notes. Click a task in the notch to tick it. "
                             "Write and edit lists and notes on the Lists & Notes page.",
                    "music": "what is playing in any app, like Spotify or YouTube, with play, pause, skip, "
                             "jump back or ahead, and the volume."}[kind]
            note = QPushButton(f"{icons.glyph(logic.KIND_ICONS[kind])}\n\nThis page shows {what}")
            note.setObjectName("cell")
            note.setStyleSheet(f"font-family:'Segoe UI','{icons.FONT}';font-size:13px;color:{ui.MUTED};padding:16px;")
            note.setEnabled(False)
            note.setFixedHeight(CELL_H * 2)
            self.grid.addWidget(note, 0, 0, 1, logic.COLS)
            return
        placed, _ = logic.place(cfg["pages"][page]["items"])
        used = set()
        for idx, (item, r, c, s) in enumerate(placed):
            icon, name, tip, wide = item_info(item, widgets, scs)
            b = Cell(icon, name, wide)
            b.setCheckable(True)
            b.setChecked(idx == selected)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"{name}  ·  {tip}\nClick to pick it, double-click to rename it.")
            b.setFixedHeight(CELL_H)
            b.clicked.connect(lambda _=0, i=idx: self.tab.select(i))
            b.mouseDoubleClickEvent = lambda e, i=idx: (self.tab.select(i, toggle=False), self.tab.rename_item())
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos, i=idx, b=b: self.tab.cell_menu(i, b.mapToGlobal(pos)))
            self.grid.addWidget(b, r, c, 1, s)
            used.update((r, c + k) for k in range(s))
        for r in range(logic.ROWS):
            for c in range(logic.COLS):
                if (r, c) not in used:
                    e = QPushButton(icons.glyph("@add"))
                    e.setFont(icons.font(16))
                    e.setObjectName("empty")
                    e.setCursor(Qt.PointingHandCursor)
                    e.setToolTip("Add a widget or shortcut here")
                    e.setFixedHeight(CELL_H)
                    e.clicked.connect(self.tab.open_picker)
                    self.grid.addWidget(e, r, c)


class AddPicker(QDialog):
    """Everything you can add, in categories down the side, with a search box."""

    def __init__(self, parent, widgets, scs, here, on_new_shortcut=None):
        super().__init__(parent)
        self.setWindowTitle("Add to the notch")
        self.setStyleSheet(PICKER_STYLE)
        self.resize(760, 520)
        self.chosen = None
        self.entries = []                               # (category, item, icon, name, tip)
        for wid, w in widgets.items():
            self.entries.append((w["module"], {"w": wid}, w["icon"], w["title"], f"Widget · {w['module']}"))
        for sid, s in scs.items():
            self.entries.append((self.kind(s), {"s": sid}, s["icon"], s["name"], shortcuts.describe(s)))
        self.here = here

        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Search, for example: copy, timer, YouTube")
        self.search.addAction(icons.qicon("@search", 16, ui.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.fill)

        self.cats = QListWidget()
        self.cats.setObjectName("cats")
        self.cats.setFixedWidth(200)
        self.add_cat("All", "@apps")
        self.add_heading("Widgets")
        for m in dict.fromkeys(w["module"] for w in widgets.values()):
            self.add_cat(m, next(w["icon"] for w in widgets.values() if w["module"] == m))
        self.add_heading("Shortcuts")
        for name, icon in (("Keyboard", "@keyboard"), ("Apps and Windows", "@apps"), ("Media", "@music"),
                           ("Locker", "@home"), ("Yours", "@star")):
            if any(e[0] == name for e in self.entries):
                self.add_cat(name, icon)
        self.cats.setCurrentRow(0)
        self.cats.currentRowChanged.connect(lambda *_: self.fill())

        self.items = QListWidget()
        self.items.setObjectName("items")
        self.items.setViewMode(QListView.IconMode)
        self.items.setMovement(QListView.Static)
        self.items.setResizeMode(QListView.Adjust)
        self.items.setGridSize(QSize(128, 104))
        self.items.setIconSize(QSize(28, 28))
        self.items.setUniformItemSizes(True)
        self.items.setWordWrap(True)
        self.items.setSpacing(0)
        self.items.itemClicked.connect(self.pick)

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(12)
        v.addWidget(ui.label("Add to the notch", 20, bold=True))
        v.addWidget(self.search)
        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self.cats)
        body.addWidget(self.items, 1)
        v.addLayout(body, 1)
        foot = [ui.muted("Click one to add it. Widgets take 2 spaces, shortcuts take 1."), None]
        if on_new_shortcut:
            foot.append(ui.button("Make my own shortcut", lambda: (self.reject(), on_new_shortcut()), "ghost"))
        foot.append(ui.button("Close", self.reject))
        v.addWidget(ui.row(*foot))
        self.fill()
        self.search.setFocus()

    @staticmethod
    def kind(s):
        if not s["builtin"]:
            return "Yours"
        if s["kind"] == "page":
            return "Locker"
        if s["kind"] == "keys":
            return "Media" if set(s["keys"]) & MEDIA_KEYS else "Keyboard"
        return "Apps and Windows"

    def add_cat(self, name, icon):
        it = QListWidgetItem(icons.qicon(icon, 16, ui.MUTED), "  " + name)
        it.setData(Qt.UserRole, name)
        self.cats.addItem(it)

    def add_heading(self, name):
        it = QListWidgetItem(name.upper())
        it.setFlags(Qt.NoItemFlags)
        self.cats.addItem(it)

    def fill(self):
        cat_item = self.cats.currentItem()
        cat = cat_item.data(Qt.UserRole) if cat_item else "All"
        words = self.search.text().lower().split()
        self.items.clear()
        for category, item, icon, name, tip in self.entries:
            if words:                                   # searching looks everywhere
                if not all(w in f"{name} {tip} {category}".lower() for w in words):
                    continue
            elif cat != "All" and category != cat:
                continue
            it = QListWidgetItem(icons.qicon(icon, 28), name)
            it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            it.setSizeHint(QSize(118, 94))
            it.setData(Qt.UserRole, item)
            if item in self.here:
                it.setFlags(Qt.NoItemFlags)
                it.setToolTip("Already on this page")
            else:
                it.setToolTip(tip)
            self.items.addItem(it)

    def pick(self, it):
        if it.flags() & Qt.ItemIsEnabled:
            self.chosen = it.data(Qt.UserRole)
            self.accept()


class LayoutTab(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.db, self.app = page, page.db, page.app
        self.page_i, self.sel = 0, None
        l = QVBoxLayout(self)
        l.setSpacing(14)

        # -- the editor first: it is what you come here for
        self.editor = PageEditor(self)
        self.msg = ui.label("", 14, ui.GOOD)
        self.add_b = ui.button("  Add", self.open_picker, "primary")
        self.add_b.setIcon(icons.qicon("@add", 14, "#ffffff"))
        self.tools = []
        for icon, tip, fn in (("@edit", "Rename and change symbol", self.rename_item),
                              ("@left", "Move earlier", lambda: self.move(-1)),
                              ("@right", "Move later", lambda: self.move(1)),
                              ("@delete", "Remove from this page", self.remove)):
            b = ui.button("", fn, "ghost")
            b.setIcon(icons.qicon(icon, 16))
            b.setToolTip(tip)
            self.tools.append(b)
        self.picked = ui.label("", 14, ui.MUTED, wrap=False)
        self.space = ui.label("", 13, ui.MUTED, wrap=False)
        l.addWidget(ui.card(
            ui.muted("This is your notch. Click a tile to pick it, double-click to rename it, "
                     "and click ＋ or Add to put something new on this page."),
            self.editor,
            ui.row(self.picked, *self.tools, None, self.space, self.add_b),
            self.msg, heading="Layout"))

        # -- then the settings, tidied into rows
        self.enabled = QCheckBox("Show the notch at the top of my screen")
        self.size, self.size_label = self.slider(logic.SIZE_MIN, logic.SIZE_MAX, self.save_size)
        self.pill_size, self.pill_label = self.slider(logic.PILL_MIN, logic.PILL_MAX, self.save_settings)
        self.opacity, self.opacity_label = self.slider(logic.OPACITY_MIN, logic.OPACITY_MAX, self.save_size)
        self.opacity.setToolTip("Lower it to see your screen through the notch. The text stays solid.")
        self.open_on = QComboBox()
        self.open_on.addItems(logic.OPEN_ON)
        self.style_box = QComboBox()
        self.style_box.addItems(logic.STYLES)
        self.style_box.setToolTip("Floating: a rounded island with a small gap above it, for the pill and the open notch")
        self.style_box.activated.connect(self.save_size)
        self.fullscreen = QCheckBox("Hide it while a full-screen app, video or game is open")
        self.labels = QCheckBox("Show names under shortcut symbols")
        self.show_pill = QCheckBox("Show the small pill")
        self.show_pill.setToolTip("When off, nothing shows at the top of your screen. Move the mouse to the top middle to open the notch.")
        self.pill_hint = ui.muted("Off: nothing shows at the top. Move your mouse to the very top middle of the screen to open the notch.")
        self.pill = {k: QCheckBox(t) for k, t in (("clock", "Time"), ("study", "Study session"), ("timers", "Timers"),
                                                    ("stats", "PC stats when idle"))}
        for box in (self.enabled, self.show_pill, self.fullscreen, self.labels, *self.pill.values()):
            box.clicked.connect(self.save_settings)
        self.open_on.activated.connect(self.save_settings)

        def line(name, *rest):
            lab = ui.label(name, 14, ui.MUTED, wrap=False)
            lab.setFixedWidth(150)
            return ui.row(lab, *rest)
        l.addWidget(ui.card(
            self.enabled,
            ui.row(self.show_pill, self.pill_hint),
            line("Small notch size", self.pill_size, self.pill_label),
            line("Open notch size", self.size, self.size_label),
            line("Opacity", self.opacity, self.opacity_label),
            line("Shape", self.style_box),
            line("Opens on", self.open_on),
            line("Small notch shows", *self.pill.values()),
            self.labels, self.fullscreen, heading="Settings"))
        l.addStretch()
        self.load()

    # -- data -------------------------------------------------------------
    def load(self):
        self.cfg = logic.config(self.db)
        self.enabled.setChecked(self.cfg["enabled"])
        self.fullscreen.setChecked(self.cfg["hide_fullscreen"])
        self.labels.setChecked(self.cfg.get("labels", False))
        self.show_pill.setChecked(self.cfg["show_pill"])
        for s, text, key in ((self.size, self.size_label, "size"), (self.pill_size, self.pill_label, "pill_size"),
                             (self.opacity, self.opacity_label, "opacity")):
            s.blockSignals(True)
            s.setValue(self.cfg[key])
            s.blockSignals(False)
            text.setText(f"{self.cfg[key]}%")
        self.open_on.setCurrentText(self.cfg["open_on"])
        self.style_box.setCurrentText(self.cfg["style"])
        for k, box in self.pill.items():
            box.setChecked(self.cfg["pill"][k])
        self.widgets, self.scs = registry.widgets(self.db), shortcuts.all_shortcuts(self.db)
        self.page_i = min(self.page_i, len(self.cfg["pages"]) - 1)
        self.draw()

    def items(self):
        return self.cfg["pages"][self.page_i]["items"]

    def draw(self):
        if self.sel is not None and not 0 <= self.sel < len(self.items()):
            self.sel = None
        self.editor.render(self.cfg, self.page_i, self.sel, self.widgets, self.scs)
        used = logic.spaces_used(self.items())
        special = logic.kind(self.cfg["pages"][self.page_i])
        self.space.setText("" if special else f"{used}/{logic.COLS * logic.ROWS} spaces")
        self.add_b.setEnabled(not special)
        if self.sel is None:
            self.picked.setText("Pick a tile to edit it")
        else:
            self.picked.setText(item_info(self.items()[self.sel], self.widgets, self.scs)[1])
        for b in self.tools:
            b.setEnabled(self.sel is not None)

    def current(self):
        return self.page_i

    def commit(self, msg=""):
        logic.save(self.db, self.cfg)
        notch = getattr(self.app, "notch", None)
        if notch is not None:
            notch.reload()
        self.msg.setStyleSheet(f"font-size:14px;color:{ui.GOOD};")
        self.msg.setText(msg)
        self.draw()

    def fail(self, e):
        self.msg.setStyleSheet(f"font-size:14px;color:{ui.WARN};")
        self.msg.setText(str(e) + ".")

    # -- settings ---------------------------------------------------------
    def slider(self, low, high, on_done):
        """A percent slider that saves a moment after you stop moving it."""
        s = QSlider(Qt.Horizontal)
        s.setRange(low, high)
        s.setSingleStep(5)
        s.setPageStep(10)
        s.setMinimumWidth(280)
        text = ui.label("", 14, wrap=False)
        wait = QTimer(self)
        wait.setSingleShot(True)
        wait.setInterval(300)
        wait.timeout.connect(on_done)
        s.valueChanged.connect(lambda v: (text.setText(f"{v}%"), wait.start()))
        return s, text

    def save_size(self):
        self.save_settings()
        notch = getattr(self.app, "notch", None)
        if notch is not None and self.cfg["enabled"]:
            notch.preview()

    def save_settings(self):
        self.cfg["enabled"] = self.enabled.isChecked()
        self.cfg["hide_fullscreen"] = self.fullscreen.isChecked()
        self.cfg["labels"] = self.labels.isChecked()
        self.cfg["show_pill"] = self.show_pill.isChecked()
        self.cfg["size"] = self.size.value()
        self.cfg["pill_size"] = self.pill_size.value()
        self.cfg["opacity"] = self.opacity.value()
        self.cfg["open_on"] = self.open_on.currentText()
        self.cfg["style"] = self.style_box.currentText()
        self.cfg["pill"] = {k: b.isChecked() for k, b in self.pill.items()}
        self.commit("Saved.")

    # -- pages ------------------------------------------------------------
    def pick_page(self, i):
        self.page_i, self.sel = i, None
        self.msg.setText("")
        self.draw()

    def page_menu(self, anchor):
        menu = QMenu(self)
        menu.addAction(icons.qicon("@edit", 16), "Rename page", self.rename)
        menu.addAction(icons.qicon("@left", 16), "Move page left", lambda: self.move_page(-1))
        menu.addAction(icons.qicon("@right", 16), "Move page right", lambda: self.move_page(1))
        menu.addSeparator()
        menu.addAction(icons.qicon("@add", 16), "New page", self.new_page)
        kinds = {logic.kind(p) for p in self.cfg["pages"]}
        for k, name in logic.KINDS.items():
            if k not in kinds:
                menu.addAction(icons.qicon(logic.KIND_ICONS[k], 16), f"Add the {name} page",
                               lambda k=k: self.new_special(k))
        menu.addAction(icons.qicon("@delete", 16, ui.BAD), "Delete page", self.delete_page)
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def new_page(self):
        name, ok = QInputDialog.getText(self, "New page", "Name for the new page:")
        if ok:
            try:
                self.page_i = logic.add_page(self.cfg, name)
            except ValueError as e:
                return self.fail(e)
            self.sel = None
            self.commit(f"Page {self.cfg['pages'][self.page_i]['name']} added. Click ＋ to fill it.")

    def new_special(self, kind):
        try:
            self.page_i = logic.add_page(self.cfg, "", kind)
        except ValueError as e:
            return self.fail(e)
        self.sel = None
        self.commit(f"The {logic.KINDS[kind]} page is back.")

    def rename(self):
        name, ok = QInputDialog.getText(self, "Rename page", "New name:", text=self.cfg["pages"][self.page_i]["name"])
        if ok:
            try:
                logic.rename_page(self.cfg, self.page_i, name)
            except ValueError as e:
                return self.fail(e)
            self.commit("Renamed.")

    def move_page(self, d):
        self.page_i = logic.move_page(self.cfg, self.page_i, d)
        self.commit()

    def delete_page(self):
        p = self.cfg["pages"][self.page_i]
        if (p["items"] or logic.kind(p)) and not ui.confirm(self, "Delete page", f"Delete the page {p['name']} and everything on it?", "Delete"):
            return
        try:
            logic.delete_page(self.cfg, self.page_i)
        except ValueError as e:
            return self.fail(e)
        self.page_i, self.sel = max(0, self.page_i - 1), None
        self.commit("Page deleted.")

    # -- items ------------------------------------------------------------
    def select(self, i, toggle=True):
        self.sel = None if toggle and self.sel == i else i
        self.msg.setText("")
        self.draw()

    def rename_item(self):
        """Your own name and symbol for the picked tile (built-in ones can be reset)."""
        if self.sel is None:
            return self.fail("Click a tile first")
        item = self.items()[self.sel]
        if "w" in item:
            spec, key = self.widgets.get(item["w"]), f"w:{item['w']}"
            if not spec:
                return self.fail("That widget is not available")
            name, icon, dname, dicon = spec["title"], spec["icon"], spec["default_title"], spec["default_icon"]
        else:
            spec, key = self.scs.get(item["s"]), f"s:{item['s']}"
            if not spec:
                return self.fail("That shortcut is not available")
            name, icon = spec["name"], spec["icon"]
            dname, dicon = spec.get("default_name", name), spec.get("default_icon", icon)
        dlg = RenameDialog(self, name, icon, dname, dicon)
        if not dlg.exec():
            return
        new_name, new_icon = dlg.values()
        try:
            if "s" in item and not spec["builtin"]:
                shortcuts.rename_custom(self.db, item["s"], new_name or name, new_icon or icon)
            else:
                shortcuts.relabel(self.db, key, new_name, new_icon, dname, dicon)
        except ValueError as e:
            return self.fail(e)
        self.widgets, self.scs = registry.widgets(self.db), shortcuts.all_shortcuts(self.db)
        self.commit("Renamed. It shows the new name everywhere.")

    def cell_menu(self, i, pos):
        self.sel = i
        self.draw()
        menu = QMenu(self)
        menu.addAction(icons.qicon("@edit", 16), "Rename and change symbol", self.rename_item)
        menu.addAction(icons.qicon("@left", 16), "Move earlier", lambda: self.move(-1))
        menu.addAction(icons.qicon("@right", 16), "Move later", lambda: self.move(1))
        menu.addSeparator()
        menu.addAction(icons.qicon("@delete", 16, ui.BAD), "Remove", self.remove)
        menu.exec(pos)

    def move(self, d):
        if self.sel is None:
            return self.fail("Click a tile first")
        try:
            self.sel = logic.move(self.cfg, self.page_i, self.sel, d)
        except ValueError as e:
            return self.fail(e)
        self.commit()

    def remove(self):
        if self.sel is None:
            return self.fail("Click a tile first")
        logic.remove(self.cfg, self.page_i, self.sel)
        self.sel = None
        self.commit("Removed.")

    def add(self, item):
        try:
            logic.add(self.cfg, self.page_i, item)
        except ValueError as e:
            return self.fail(e)
        self.sel = len(self.items()) - 1
        self.commit(f"Added to {self.cfg['pages'][self.page_i]['name']}.")

    def open_picker(self):
        if logic.kind(self.cfg["pages"][self.page_i]):
            return self.fail("This page shows something of its own. Pick another page to add widgets and shortcuts")
        dlg = AddPicker(self, self.widgets, self.scs, self.items(),
                        lambda: self.page.tabs.setCurrentWidget(self.page.shortcuts_tab))
        if dlg.exec() and dlg.chosen:
            self.add(dlg.chosen)
