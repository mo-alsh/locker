"""Notch & Shortcuts: customise the notch, make shortcuts, set timers."""
import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QLineEdit, QListView, QListWidget, QListWidgetItem, QSpinBox,
    QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from ...core import icons, registry, shortcuts, timers, ui
from . import logic
from .editor import LayoutTab
from .symbols import IconButton, RenameDialog
from .tiles import WIDGETS


TILE_LIST = f"""
QListWidget#tiles {{ background: {ui.NOTCH_BG}; border: 1px solid #241f33; border-radius: 22px; padding: 8px; outline: 0; }}
QListWidget#tiles::item {{ background: #17151d; border: 1px solid #24212d; border-radius: 16px; margin: 4px;
    padding: 4px; color: {ui.TEXT}; }}
QListWidget#tiles::item:hover {{ border-color: {ui.ACCENT}; }}
QListWidget#tiles::item:selected {{ border: 2px solid {ui.ACCENT}; background: {ui.SEL2}; }}
"""


class KeyBox(QLineEdit):
    """Click it and press a shortcut. It records the keys instead of typing them."""
    recorded = Signal(list)

    def __init__(self):
        super().__init__()
        self.setPlaceholderText("Click here, then press the keys, for example Ctrl + Shift + K")

    def event(self, e):
        if e.type() == QEvent.KeyPress:            # catch Tab and Enter too
            self.keyPressEvent(e)
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        name = shortcuts.FROM_VK.get(e.nativeVirtualKey())
        m = e.modifiers()
        mods = [k for k, flag in (("ctrl", Qt.ControlModifier), ("shift", Qt.ShiftModifier), ("alt", Qt.AltModifier),
                                  ("win", Qt.MetaModifier)) if m & flag]
        if name in shortcuts.MODS and name not in mods:
            mods.append(name)
        keys = [k for k in shortcuts.MODS if k in mods] + ([name] if name and name not in shortcuts.MODS else [])
        self.setText(shortcuts.keys_text(keys))
        if name and name not in shortcuts.MODS:
            self.recorded.emit(keys)


class ShortcutsTab(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page, self.db, self.app = page, page.db, page.app
        self.editing = None
        l = QVBoxLayout(self)
        # Shortcuts shown as tiles, the same as in the notch.
        self.list = QListWidget()
        self.list.setObjectName("tiles")
        self.list.setStyleSheet(TILE_LIST)
        self.list.setViewMode(QListView.IconMode)
        self.list.setMovement(QListView.Static)
        self.list.setResizeMode(QListView.Adjust)
        self.list.setGridSize(QSize(128, 100))
        self.list.setIconSize(QSize(26, 26))
        self.list.setUniformItemSizes(True)
        self.list.setWordWrap(True)
        self.list.setSpacing(0)
        self.list.setMinimumHeight(330)
        self.list.itemDoubleClicked.connect(lambda *_: self.run_selected())
        self.list.currentItemChanged.connect(lambda *_: self.describe())
        self.list_msg = ui.label("", 15, ui.GOOD)
        l.addWidget(ui.card(
            self.list, self.list_msg,
            ui.row(ui.button("Run", self.run_selected), ui.button("Add to notch", self.pin, "primary"),
                   ui.button("Edit", self.edit), ui.button("Delete", self.delete)),
            ui.muted("Click a tile to see what it does. Double-click to run it. Edit lets you rename any of them "
                     "and change its symbol. Make your own below. Yours have a ★."),
            heading="All shortcuts"))

        self.name, self.icon = QLineEdit(), IconButton("@star")
        self.name.setPlaceholderText("Name, for example: Open YouTube")
        self.name.setMaxLength(30)
        self.kind = QComboBox()
        for k, t in shortcuts.KINDS.items():
            self.kind.addItem(t, k)
        self.forms = QStackedWidget()
        self.kind.currentIndexChanged.connect(self.forms.setCurrentIndex)

        keys = QWidget()
        kl = QVBoxLayout(keys)
        kl.setContentsMargins(0, 0, 0, 0)
        self.record = KeyBox()
        self.record.recorded.connect(self.recorded)
        self.mod_boxes = {m: QCheckBox(shortcuts.key_label(m)) for m in shortcuts.MODS}
        self.key = QComboBox()
        self.key.addItem("(no main key)", "")
        for k in shortcuts.VK:
            if k not in shortcuts.MODS:
                self.key.addItem(shortcuts.key_label(k), k)
        self.key.setMaxVisibleItems(20)
        kl.addWidget(self.record)
        kl.addWidget(ui.row(*self.mod_boxes.values(), ui.label("+", wrap=False), self.key))
        kl.addWidget(ui.muted("Windows keeps some Win key shortcuts (like Win + Shift + S) for itself while you press them. "
                              "For those, tick the boxes and pick the key instead."))
        opener = QWidget()
        ol = QVBoxLayout(opener)
        ol.setContentsMargins(0, 0, 0, 0)
        self.target = QLineEdit()
        self.target.setPlaceholderText("A website like youtube.com, or pick an app or file with Browse")
        ol.addWidget(ui.row(self.target, ui.button("Browse…", self.browse)))
        ol.addWidget(ui.muted("Tip: to open an app, browse to its shortcut in the Start menu folder or its .exe file."))
        pages = QWidget()
        pl = QVBoxLayout(pages)
        pl.setContentsMargins(0, 0, 0, 0)
        self.page_pick = QComboBox()
        for m in registry.discover():
            self.page_pick.addItem(icons.qicon(m["icon"], 16), m["title"], m["id"])
        pl.addWidget(ui.row(self.page_pick))
        for w in (keys, opener, pages):
            self.forms.addWidget(w)

        self.form_title = ui.label("New shortcut", 18, bold=True)
        self.save_b = ui.button("Save shortcut", self.save, "primary")
        self.cancel_b = ui.button("Cancel editing", self.reset)
        self.msg = ui.label("", 15, ui.WARN)
        l.addWidget(ui.card(
            self.form_title, ui.row(self.icon, self.name), ui.row(ui.label("It should", wrap=False), self.kind),
            self.forms, ui.row(self.save_b, ui.button("Test it", self.test), self.cancel_b), self.msg))
        l.addStretch()
        self.reset()
        self.load()

    def load(self, select=None):
        self.scs = shortcuts.all_shortcuts(self.db)
        self.list.clear()
        for sid, s in self.scs.items():
            it = QListWidgetItem(icons.qicon(s["icon"], 26), s["name"] + ("" if s["builtin"] else " ★"))
            it.setData(Qt.UserRole, sid)
            it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            it.setSizeHint(QSize(120, 92))
            it.setToolTip(shortcuts.describe(s))
            self.list.addItem(it)
            if sid == select:
                self.list.setCurrentItem(it)

    def selected(self):
        it = self.list.currentItem()
        return self.scs.get(it.data(Qt.UserRole)) if it else None

    def describe(self):
        s = self.selected()
        if s:
            self.say(f"{s['name']}:  {shortcuts.describe(s)}" + ("" if s["builtin"] else "   (yours)"))

    def say(self, text, good=True):
        self.list_msg.setStyleSheet(f"font-size:15px;color:{ui.GOOD if good else ui.WARN};")
        self.list_msg.setText(text)

    def run_selected(self):
        s = self.selected()
        if not s:
            return self.say("Click a shortcut first.", False)
        try:
            shortcuts.run(s, self.app)
        except OSError as e:
            self.say(f"Windows could not open it: {e.strerror or e}", False)

    def pin(self):
        s = self.selected()
        if not s:
            return self.say("Click a shortcut first.", False)
        cfg = logic.config(self.db)
        i = logic.add_anywhere(cfg, {"s": s["id"]}, self.page.layout_tab.current())
        logic.save(self.db, cfg)
        notch = getattr(self.app, "notch", None)
        if notch is not None:
            notch.reload()
        self.page.layout_tab.load()
        self.say(f"{s['name']} is on the notch page {cfg['pages'][i]['name']}.")

    def edit(self):
        s = self.selected()
        if not s:
            return self.say("Click one of your shortcuts first.", False)
        if s["builtin"]:
            # Built-in: you can change its name and symbol, not what it does.
            dlg = RenameDialog(self, s["name"], s["icon"], s["default_name"], s["default_icon"])
            if dlg.exec():
                try:
                    shortcuts.relabel(self.db, f"s:{s['id']}", *dlg.values(), s["default_name"], s["default_icon"])
                except ValueError as e:
                    return self.say(str(e) + ".", False)
                self.load(s["id"])
                self.page.layout_tab.load()
                notch = getattr(self.app, "notch", None)
                if notch is not None:
                    notch.reload()
                self.say("Renamed.")
            return
        self.editing = s["id"]
        self.name.setText(s["name"])
        self.icon.set_value(s["icon"])
        self.kind.setCurrentIndex(list(shortcuts.KINDS).index(s["kind"]))
        if s["kind"] == "keys":
            self.set_keys(s["keys"])
        elif s["kind"] == "open":
            self.target.setText(s["target"])
        else:
            self.page_pick.setCurrentIndex(max(0, self.page_pick.findData(s["target"])))
        self.form_title.setText(f"Editing {s['name']}")
        self.save_b.setText("Save changes")
        self.cancel_b.show()
        self.name.setFocus()

    def delete(self):
        s = self.selected()
        if not s or s["builtin"]:
            return self.say("Pick one of your own shortcuts to delete.", False)
        if ui.confirm(self, "Delete shortcut", f"Delete the shortcut {s['name']}? It is also taken off the notch.", "Delete"):
            shortcuts.delete_custom(self.db, s["id"])
            cfg = logic.config(self.db)
            logic.remove_everywhere(cfg, {"s": s["id"]})
            logic.save(self.db, cfg)
            notch = getattr(self.app, "notch", None)
            if notch is not None:
                notch.reload()
            if self.editing == s["id"]:
                self.reset()
            self.load()
            self.page.layout_tab.load()
            self.say("Deleted.")

    # -- the form ---------------------------------------------------------
    def set_keys(self, keys):
        for m, box in self.mod_boxes.items():
            box.setChecked(m in keys)
        main = [k for k in keys if k not in shortcuts.MODS]
        self.key.setCurrentIndex(max(0, self.key.findData(main[0] if main else "")))
        self.record.setText(shortcuts.keys_text(keys))

    def recorded(self, keys):
        self.set_keys(keys)

    def form_keys(self):
        return [m for m, b in self.mod_boxes.items() if b.isChecked()] + ([self.key.currentData()] if self.key.currentData() else [])

    def form_value(self):
        kind = self.kind.currentData()
        return kind, {"keys": self.form_keys, "open": self.target.text, "page": self.page_pick.currentData}[kind]()

    def reset(self):
        self.editing = None
        self.name.clear()
        self.icon.set_value("@star")
        self.target.clear()
        self.record.clear()
        self.set_keys([])
        self.record.clear()
        self.kind.setCurrentIndex(0)
        self.form_title.setText("New shortcut")
        self.save_b.setText("Save shortcut")
        self.cancel_b.hide()
        self.msg.setText("")

    def save(self):
        kind, value = self.form_value()
        try:
            sid = shortcuts.save_custom(self.db, self.name.text(), self.icon.value(), kind, value, self.editing)
        except ValueError as e:
            self.msg.setText(str(e) + ".")
            return
        was = self.editing
        self.reset()
        self.load(select=sid)
        self.page.layout_tab.load()
        notch = getattr(self.app, "notch", None)
        if notch is not None:
            notch.reload()
        self.say("Saved. Press Add to notch to put it on the notch." if not was else "Changes saved.")

    def test(self):
        kind, value = self.form_value()
        try:
            if kind == "keys":
                value = shortcuts.check_keys(value)
            sc = {"kind": kind, "name": self.name.text() or "Test", "keys" if kind == "keys" else "target": value}
            if kind == "open" and not value.strip():
                raise ValueError("Type what to open first")
            if kind == "keys":
                # Give you a moment to click into another window first.
                self.msg.setText(f"Pressing {shortcuts.keys_text(value)} in 3 seconds. Click into the app you want to test it in.")
                QTimer.singleShot(3000, lambda: (shortcuts.run(sc, self.app), self.msg.setText("Done.")))
                return
            shortcuts.run(sc, self.app)
        except (ValueError, OSError) as e:
            self.msg.setText(f"{e}.")

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Pick an app or file")
        if path:
            self.target.setText(path.replace("/", "\\"))
            if not self.name.text():
                self.name.setText(path.rsplit("/", 1)[-1].rsplit(".", 1)[0][:30])


class TimersTab(QWidget):
    def __init__(self, page):
        super().__init__()
        self.db = page.db
        l = QVBoxLayout(self)
        self.hours, self.minutes, self.seconds = QSpinBox(), QSpinBox(), QSpinBox()
        for box, top, suffix in ((self.hours, 23, " h"), (self.minutes, 59, " min"), (self.seconds, 59, " s")):
            box.setRange(0, top)
            box.setSuffix(suffix)
            box.setMinimumSize(100, 40)
        self.minutes.setValue(10)
        self.label = QLineEdit()
        self.label.setPlaceholderText("Label (optional), for example: Pasta")
        self.label.setMaxLength(40)
        self.label.returnPressed.connect(self.start)
        self.msg = ui.label("", 15, ui.WARN)
        presets = [ui.button(f"{m} min", lambda m=m: self.quick(m)) for m in (1, 5, 10, 15, 25, 45, 60)]
        l.addWidget(ui.card(ui.row(self.hours, self.minutes, self.seconds), self.label,
                            ui.row(ui.button("Start timer", self.start, "primary")), ui.row(*presets), self.msg,
                            heading="New timer"))
        self.list = QListWidget()
        self.list.setMinimumHeight(180)
        l.addWidget(ui.card(self.list, ui.row(ui.button("Cancel selected", self.cancel)),
                            ui.muted("When a timer ends you get a pop-up and a sound. Timers keep going if you close this window, "
                                     "and even after a restart."), heading="Running timers"))
        l.addStretch()
        self.ids = []
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.load)
        self.timer.start(1000)
        self.load()

    def quick(self, m):
        self.hours.setValue(m // 60)
        self.minutes.setValue(m % 60)
        self.seconds.setValue(0)
        self.start()

    def start(self):
        secs = self.hours.value() * 3600 + self.minutes.value() * 60 + self.seconds.value()
        try:
            timers.add(self.db, secs, self.label.text())
        except ValueError as e:
            self.msg.setText(str(e) + ".")
            return
        self.msg.setText("")
        self.label.clear()
        self.load()

    def load(self):
        if not self.isVisible() and self.ids:
            return
        items = timers.active(self.db)
        ids = [t["id"] for t in items] or ["none"]
        if ids != self.ids:
            row = self.list.currentRow()
            self.list.clear()
            if not items:
                self.list.addItem("No timers running.")
            for _ in items:
                self.list.addItem("")
            self.ids = ids
            if items:
                self.list.setCurrentRow(min(row, len(items) - 1))
        for i, t in enumerate(items):
            self.list.item(i).setText(f"{timers.clock(t['end'] - time.time())}    {t['label']}")

    def cancel(self):
        row = self.list.currentRow()
        items = timers.active(self.db)
        if 0 <= row < len(items):
            timers.cancel(self.db, items[row]["id"])
            self.load()


class NotchPage(ui.Page):
    heading = "Notch & Shortcuts"

    def build(self):
        tabs = self.tabs = QTabWidget()
        self.layout_tab = LayoutTab(self)
        self.shortcuts_tab = ShortcutsTab(self)
        self.timers_tab = TimersTab(self)
        for w, t in ((self.layout_tab, "Notch layout"), (self.shortcuts_tab, "Shortcuts"), (self.timers_tab, "Timers")):
            tabs.addTab(w, t)
        self.body.addWidget(tabs)

    def refresh(self):
        self.layout_tab.load()
        self.shortcuts_tab.load()
        self.timers_tab.load()


MODULE = {"id": "notch", "title": "Notch & Shortcuts", "icon": "@apps", "order": 80, "page": NotchPage, "widgets": WIDGETS}
