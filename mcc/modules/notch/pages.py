"""Notch pages that are not a grid of tiles: your Apps, and your Lists and notes."""
import logging
import math

from PySide6.QtCore import QEvent, QObject, QPointF, QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPlainTextEdit,
    QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from ...core import apps, icons, notes, ui
from ...core import tiles as tilekit
from ...core.tiles import text

APP_H, HEAD_H, APP_ICON = 70, 30, 34
TILE_BG, TILE_LINE = ui.TILE, ui.TILE_LINE


def small_button(label, fn, tip=""):
    b = QPushButton(label)
    b.setObjectName("tbtn")
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    b.setToolTip(tip)
    b.clicked.connect(lambda *_: fn())
    return b


def app_icon(app, size=APP_ICON):
    path = apps.icon_file(app, 64)
    if path:
        return QPixmap(path).scaled(size * 2, size * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return icons.pixmap("@window", size)


# -- Apps -----------------------------------------------------------------
class AppButton(QPushButton):
    def __init__(self, panel, app):
        super().__init__()
        self.panel, self.app_info = panel, app
        self.setObjectName("app")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(APP_H)
        self.setToolTip(f"{app['name']}\nClick to open, right-click for more")
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 6, 2, 4)
        v.setSpacing(4)
        pic = QLabel()
        pm = app_icon(app)
        pm.setDevicePixelRatio(2)
        pic.setPixmap(pm)
        pic.setAlignment(Qt.AlignCenter)
        pic.setAttribute(Qt.WA_TransparentForMouseEvents)
        v.addWidget(pic)
        name = text("", 11, ui.TEXT)
        name.setAlignment(Qt.AlignCenter)
        name.setText(name.fontMetrics().elidedText(app["name"], Qt.ElideRight, 92))
        name.setAttribute(Qt.WA_TransparentForMouseEvents)
        v.addWidget(name)
        if panel.editing:
            x = QLabel(icons.glyph("@close"), self)
            x.setFont(icons.font(9))
            x.setStyleSheet(f"font-family:'{icons.FONT}';font-size:9px;background:{ui.BAD};color:white;"
                            "border-radius:9px;min-width:18px;max-width:18px;min-height:18px;max-height:18px;")
            x.setAlignment(Qt.AlignCenter)
            x.move(6, 4)
            x.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.clicked.connect(self.pressed_app)

    def pressed_app(self):
        if self.panel.editing:
            self.panel.remove(self.app_info)
        else:
            self.panel.open(self.app_info)

    def paintEvent(self, e):
        if self.underMouse():
            tilekit.paint_panel(self, ui.TILE_HOVER, ui.LINE2, 14)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def contextMenuEvent(self, e):
        a = self.app_info
        menu = QMenu(self)
        menu.addAction(icons.qicon("@openfile", 16), "Open", lambda: self.panel.open(a))
        menu.addAction(icons.qicon("@newwindow", 16), "Open a new window", lambda: self.panel.open(a, new=True))
        menu.addSeparator()
        menu.addAction(icons.qicon("@left", 16), "Move left", lambda: self.panel.move(a, -1))
        menu.addAction(icons.qicon("@right", 16), "Move right", lambda: self.panel.move(a, 1))
        menu.addAction(icons.qicon("@delete", 16, ui.BAD), "Remove from Apps", lambda: self.panel.remove(a))
        menu.exec(e.globalPos())


class AppsPanel(QWidget):
    """A grid of your apps with their real icons, like a phone's home screen."""

    def __init__(self, notch):
        super().__init__()
        self.notch, self.db, self.editing = notch, notch.db, False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        head = QHBoxLayout()
        self.count = text("", 12, ui.MUTED)
        head.addWidget(self.count)
        head.addStretch()
        self.add_b = small_button(f"{icons.glyph('@add')}  Add", self.add, "Put another app here")
        self.edit_b = small_button("Edit", self.toggle_edit, "Remove apps")
        for b in (self.add_b, self.edit_b):
            b.setFixedHeight(26)
        self.add_b.setStyleSheet(f"font-family:'{icons.FONT}','Segoe UI';")
        head.addWidget(self.add_b)
        head.addWidget(self.edit_b)
        v.addLayout(head)
        self.grid = QGridLayout()
        self.grid.setSpacing(4)
        for c in range(apps.COLS):
            self.grid.setColumnStretch(c, 1)
        v.addLayout(self.grid)
        v.addStretch()
        self.draw()

    def draw(self):
        ui.clear(self.grid)
        mine = apps.mine(self.db)
        for i, a in enumerate(mine):
            self.grid.addWidget(AppButton(self, a), i // apps.COLS, i % apps.COLS)
        if not mine:
            self.grid.addWidget(text("No apps yet. Click Add to put some here.", 13, ui.MUTED), 0, 0, 1, apps.COLS)
        self.count.setText(f"{len(mine)}/{apps.MAX_APPS}  ·  "
                           + ("Click an app to remove it" if self.editing else "Right-click for a new window"))
        self.edit_b.setText("Done" if self.editing else "Edit")

    def wanted_height(self):
        rows = max(1, math.ceil(len(apps.mine(self.db)) / apps.COLS))
        return HEAD_H + 6 + rows * APP_H + (rows - 1) * 4

    def open(self, app, new=False):
        self.notch.collapse()
        try:
            apps.open_app(app, new_window=new)
        except OSError as e:
            self.notch.app.notify("Could not open it", f"{app['name']}: {e.strerror or e}")

    def changed(self):
        self.draw()
        self.notch.page_heights_changed()

    def remove(self, app):
        apps.remove(self.db, app["id"])
        self.changed()

    def move(self, app, d):
        apps.move(self.db, app["id"], d)
        self.changed()

    def toggle_edit(self):
        self.editing = not self.editing
        self.draw()

    def add(self):
        self.notch.collapse()
        dlg = AppPicker(apps.mine(self.db))
        if dlg.exec() and dlg.chosen:
            try:
                apps.add(self.db, dlg.chosen)
            except ValueError as e:
                self.notch.app.notify("Not added", str(e))
            self.changed()


class AppPicker(QDialog):
    """Every app on this PC, with a search box. Click one to put it on the Apps page."""

    def __init__(self, have):
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.setWindowTitle("Add an app to the notch")
        self.resize(620, 520)
        self.chosen = None
        have = {a["id"] for a in have}
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.addWidget(ui.label("Add an app", 20, bold=True))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search your apps")
        self.search.addAction(icons.qicon("@search", 16, ui.MUTED), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.filter)
        v.addWidget(self.search)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setIconSize(QSize(36, 36))
        self.list.setGridSize(QSize(110, 92))
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setMovement(QListWidget.Static)
        self.list.setWordWrap(True)
        self.list.setUniformItemSizes(True)
        self.list.itemClicked.connect(self.pick)
        v.addWidget(self.list, 1)
        v.addWidget(ui.row(ui.muted("Apps already on the page are greyed out."), None, ui.button("Close", self.reject)))
        for a in apps.installed():
            it = QListWidgetItem(a["name"])
            it.setData(Qt.UserRole, a)
            it.setData(Qt.UserRole + 1, a["name"].lower())
            if a["id"] in have:
                it.setFlags(Qt.NoItemFlags)
            self.list.addItem(it)
        self.icons_left = list(range(self.list.count()))
        from PySide6.QtCore import QTimer
        self.loader = QTimer(self)
        self.loader.timeout.connect(self.load_icons)
        self.loader.start(0)
        self.search.setFocus()

    def load_icons(self):
        """A few icons at a time, so the window opens at once."""
        for _ in range(6):
            if not self.icons_left:
                return self.loader.stop()
            it = self.list.item(self.icons_left.pop(0))
            try:
                path = apps.icon_file(it.data(Qt.UserRole), 64)
                it.setIcon(QIcon(path) if path else icons.qicon("@window", 36))
            except Exception:
                logging.exception("Icon failed")

    def filter(self, t):
        t = t.lower().strip()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(t) and t not in it.data(Qt.UserRole + 1))

    def pick(self, it):
        if it.flags() & Qt.ItemIsEnabled:
            self.chosen = it.data(Qt.UserRole)
            self.accept()


# -- Lists ----------------------------------------------------------------
class Box(QWidget):
    """A tile-looking box that follows the notch's see-through setting."""

    def paintEvent(self, e):
        tilekit.paint_panel(self, TILE_BG, TILE_LINE)


class TypeHere(QObject):
    """Lets the notch take the keyboard when you click into one of its typing boxes."""

    def __init__(self, notch, widget):
        super().__init__(widget)
        self.notch, self.widget = notch, widget
        widget.installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.MouseButtonPress:
            self.notch.begin_typing(self.widget)
        elif e.type() == QEvent.KeyPress and e.key() == Qt.Key_Escape:
            self.notch.collapse()
            return True
        return False


def typing_box(notch, w):
    TypeHere(notch, w)
    return w


class TaskRow(QPushButton):
    def __init__(self, view, item):
        super().__init__()
        self.setObjectName("task")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedHeight(28)
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 0, 8, 0)
        h.setSpacing(8)
        box = QLabel(icons.glyph("@accept") if item["done"] else "")
        box.setAlignment(Qt.AlignCenter)
        box.setStyleSheet(f"font-family:'{icons.FONT}';font-size:10px;color:#111;border-radius:5px;"
                          f"min-width:16px;max-width:16px;min-height:16px;max-height:16px;"
                          + (f"background:{ui.LIME};" if item["done"] else f"border:1.5px solid {ui.MUTED};"))
        h.addWidget(box)
        words = text("", 13, ui.MUTED if item["done"] else ui.TEXT)
        words.setText(words.fontMetrics().elidedText(item["text"], Qt.ElideRight, 520))
        if item["done"]:
            f = words.font()
            f.setStrikeOut(True)
            words.setFont(f)
        h.addWidget(words, 1)
        for w in (box, words):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setToolTip(item["text"] + "\nClick to tick it, right-click to change or remove it")
        self.clicked.connect(lambda *_: view.tick(item["id"]))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: view.task_menu(item, self.mapToGlobal(pos)))


def scroller(inner):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    s.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }")
    s.setWidget(inner)
    return s


class ChecklistView(Box):
    """One checklist filling the notch. Type a task at the bottom and press Enter.
    The same box also names a new list, renames one, or changes a task's words."""

    def __init__(self, panel):
        super().__init__()
        self.panel, self.db, self.notch = panel, panel.db, panel.notch
        self.lid, self.mode, self.target = None, "add", None
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 10)
        v.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(6)
        self.name = QPushButton()
        self.name.setObjectName("chip")
        self.name.setFocusPolicy(Qt.NoFocus)
        self.name.setCursor(Qt.PointingHandCursor)
        self.name.setToolTip("Switch list, or make, rename or delete a list")
        self.name.clicked.connect(self.list_menu)
        head.addWidget(self.name)
        self.done_text = text("", 12, ui.MUTED)
        head.addWidget(self.done_text)
        head.addStretch()
        head.addWidget(small_button("Clear done", self.clear_done, "Remove the ticked tasks"))
        v.addLayout(head)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        self.rows = QVBoxLayout(inner)
        self.rows.setContentsMargins(0, 0, 4, 0)
        self.rows.setSpacing(2)
        v.addWidget(scroller(inner), 1)
        self.box = typing_box(self.notch, QLineEdit())
        self.box.setObjectName("notchinput")
        self.box.returnPressed.connect(self.enter)
        v.addWidget(self.box)
        self.draw()

    def draw(self):
        lists = notes.checklists(self.db)
        if self.lid not in [l["id"] for l in lists]:
            self.lid = lists[0]["id"]
        l = notes.get_list(self.db, self.lid)
        self.name.setText(f"{l['name']}  {icons.glyph('@down')}")
        self.name.setStyleSheet(f"font-family:'Segoe UI','{icons.FONT}';font-size:12px;")
        done, total = notes.progress(l)
        self.done_text.setText(f"{done}/{total} done" if total else "")
        ui.clear(self.rows)
        todo = [i for i in l["items"] if not i["done"]] + [i for i in l["items"] if i["done"]]
        for i in todo:
            self.rows.addWidget(TaskRow(self, i))
        if not todo:
            self.rows.addWidget(text("Nothing to do. Type a task below and press Enter.", 13, ui.MUTED))
        self.rows.addStretch()
        self.set_mode(self.mode, self.target, keep=True)

    def set_mode(self, mode, target=None, keep=False):
        """What Enter does: add a task, name a new list, rename this list, or change a task."""
        self.mode, self.target = mode, target
        hints = {"add": "Add a task and press Enter", "new": "Name the new list, then press Enter (Esc to stop)",
                 "rename": "Type the new name for this list, then press Enter",
                 "edit": "Change the words, then press Enter"}
        self.box.setPlaceholderText(hints[mode])
        if not keep:
            if mode == "rename":
                self.box.setText(notes.get_list(self.db, self.lid)["name"])
            elif mode == "edit":
                self.box.setText(target["text"])
            else:
                self.box.clear()
            if mode != "add":
                self.notch.begin_typing(self.box)

    def enter(self):
        words = self.box.text()
        try:
            if self.mode == "add":
                notes.add_item(self.db, self.lid, words)
            elif self.mode == "new":
                self.lid = notes.new_list(self.db, words)
            elif self.mode == "rename":
                notes.rename_list(self.db, self.lid, words)
            elif self.mode == "edit":
                notes.edit_item(self.db, self.lid, self.target["id"], words)
        except ValueError as e:
            self.box.setPlaceholderText(str(e))
            return
        self.box.clear()
        self.mode = "add"
        self.panel.changed()

    def tick(self, iid):
        notes.toggle(self.db, self.lid, iid)
        self.panel.changed()

    def clear_done(self):
        notes.clear_done(self.db, self.lid)
        self.panel.changed()

    def task_menu(self, item, pos):
        menu = QMenu(self)
        menu.addAction(icons.qicon("@edit", 16), "Change the words", lambda: self.set_mode("edit", item))
        menu.addAction(icons.qicon("@delete", 16, ui.BAD), "Remove",
                       lambda: (notes.remove_item(self.db, self.lid, item["id"]), self.panel.changed()))
        menu.exec(pos)

    def list_menu(self):
        menu = QMenu(self)
        for l in notes.checklists(self.db):
            done, total = notes.progress(l)
            a = menu.addAction(f"{l['name']}   {done}/{total}", lambda lid=l["id"]: self.show_list(lid))
            a.setCheckable(True)
            a.setChecked(l["id"] == self.lid)
        menu.addSeparator()
        menu.addAction(icons.qicon("@add", 16), "New list", lambda: self.set_mode("new"))
        menu.addAction(icons.qicon("@edit", 16), "Rename this list", lambda: self.set_mode("rename"))
        menu.addAction(icons.qicon("@delete", 16, ui.BAD), "Delete this list", self.delete_list)
        menu.exec(self.name.mapToGlobal(self.name.rect().bottomLeft()))

    def show_list(self, lid):
        self.lid, self.mode = lid, "add"
        self.draw()

    def delete_list(self):
        l = notes.get_list(self.db, self.lid)
        if l["items"] and not ui.confirm(None, "Delete list", f"Delete the list {l['name']} and its {len(l['items'])} tasks?",
                                         "Delete"):
            return
        notes.delete_list(self.db, self.lid)
        self.lid = None
        self.panel.changed()


class NoteTab(QPushButton):
    """A note's tab, like a browser tab: its title and a small × to close it."""

    def __init__(self, view, note, current, width=150):
        super().__init__()
        self.setObjectName("notetab")
        self.setFixedWidth(width)
        self.setCheckable(True)
        self.setChecked(current)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(28)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 0, 4, 0)
        h.setSpacing(4)
        pic = icons.label("@note", 11, ui.TEXT if current else ui.MUTED)
        words = text("", 12, ui.TEXT if current else ui.MUTED)
        words.setText(words.fontMetrics().elidedText(notes.label(note), Qt.ElideRight, width - 52))
        pic.setFixedWidth(16)
        for w in (pic, words):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            h.addWidget(w)
        h.addStretch(1)
        x = QPushButton(icons.glyph("@close"))
        x.setObjectName("tabx")
        x.setFocusPolicy(Qt.NoFocus)
        x.setCursor(Qt.PointingHandCursor)
        x.setToolTip("Close this tab (the note stays saved)")
        x.clicked.connect(lambda *_: view.close_tab(note["id"]))
        h.addWidget(x)
        self.setToolTip(notes.label(note))
        self.clicked.connect(lambda *_: view.show_note(note["id"]))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: view.tab_menu(note["id"], self.mapToGlobal(pos)))


class NotesView(Box):
    """Notes in tabs, like a browser: + opens a new one, × closes one, and you type right here."""

    OPEN, CURRENT = "notes_open", "notes_current"

    def __init__(self, panel):
        super().__init__()
        self.panel, self.db, self.notch = panel, panel.db, panel.notch
        self.loading = False
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 10)
        v.setSpacing(6)
        strip = QHBoxLayout()
        strip.setSpacing(4)
        self.tabs = QHBoxLayout()
        self.tabs.setSpacing(3)
        strip.addLayout(self.tabs)
        plus = small_button("", self.new_note, "New note")
        plus.setIcon(icons.qicon("@add", 13))
        plus.setFixedSize(28, 26)
        strip.addWidget(plus)
        strip.addStretch()
        every = small_button("All notes", self.all_menu, "Open any note in a tab")
        every.setIcon(icons.qicon("@library", 13))
        strip.addWidget(every)
        self.every = every
        v.addLayout(strip)
        self.title = typing_box(self.notch, QLineEdit())
        self.title.setObjectName("notetitle")
        self.title.setPlaceholderText("Title")
        self.body = typing_box(self.notch, QPlainTextEdit())
        self.body.setObjectName("notebody")
        self.body.setPlaceholderText("Write your note here")
        TypeHere(self.notch, self.body.viewport())
        self.empty = text("No notes open. Click + to write one, or All notes to open one.", 13, ui.MUTED)
        self.empty.setAlignment(Qt.AlignCenter)
        v.addWidget(self.title)
        v.addWidget(self.body, 1)
        v.addWidget(self.empty, 1)
        from PySide6.QtCore import QTimer
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(500)
        self.wait.timeout.connect(self.save)
        self.title.textEdited.connect(lambda *_: self.wait.start())
        self.body.textChanged.connect(lambda: None if self.loading else self.wait.start())
        self.draw()

    # -- which notes are open ---------------------------------------------
    def open_ids(self):
        have = {n["id"] for n in notes.notes(self.db, blank=True)}
        return [i for i in (self.db.get(self.OPEN) or []) if i in have]

    def current(self):
        ids = self.open_ids()
        cur = self.db.get(self.CURRENT)
        return cur if cur in ids else (ids[-1] if ids else None)

    def set_open(self, ids, current):
        self.db.set(self.OPEN, ids)
        self.db.set(self.CURRENT, current)

    def draw(self):
        """Like a browser, there is always at least one tab: a blank note ready to type in."""
        if not self.open_ids():
            spare = [n["id"] for n in notes.notes(self.db, blank=True) if notes.is_blank(n)]
            nid = spare[0] if spare else notes.blank_note(self.db)
            self.set_open([nid], nid)
        ui.clear(self.tabs)
        ids, cur = self.open_ids(), self.current()
        for nid in ids:
            self.tabs.addWidget(NoteTab(self, notes.get_note(self.db, nid), nid == cur, self.tab_width(len(ids))))
        for w in (self.title, self.body):
            w.setVisible(cur is not None)
        self.empty.setVisible(cur is None)
        if cur is not None and cur != getattr(self, "showing", None):
            n = notes.get_note(self.db, cur)
            self.loading = True
            self.title.setText(n["title"])
            self.body.setPlainText(n["text"])
            self.loading = False
        self.showing = cur

    # -- actions -----------------------------------------------------------
    def save(self):
        cur = self.current()
        if cur is None:
            return
        try:
            notes.save_note(self.db, self.title.text(), self.body.toPlainText(), cur, keep_title=True)
        except ValueError:
            return
        self.refresh_tabs()

    def refresh_tabs(self):
        """New tab titles after typing, without touching the text you are typing."""
        ui.clear(self.tabs)
        cur = self.current()
        ids = self.open_ids()
        for nid in ids:
            self.tabs.addWidget(NoteTab(self, notes.get_note(self.db, nid), nid == cur, self.tab_width(len(ids))))
        self.panel.changed(redraw=False)

    def tab_width(self, count):
        """Tabs share the room like a browser's: wide when there are few, narrower as you open more."""
        room = self.notch.open_w - 2 * 12 - 2 * 10 - 28 - 110 - 12
        return max(64, min(170, room // max(1, count) - 3))

    def flush(self):
        if self.wait.isActive():
            self.wait.stop()
            self.save()

    def new_note(self):
        self.flush()
        cur = self.current()
        if cur is not None and notes.is_blank(notes.get_note(self.db, cur)):
            self.notch.begin_typing(self.title)         # this tab is already a fresh note
            return
        nid = notes.blank_note(self.db)
        ids = [i for i in self.open_ids() if not notes.is_blank(notes.get_note(self.db, i))]
        self.set_open(ids + [nid], nid)
        self.showing = None
        self.draw()
        self.notch.begin_typing(self.title)

    def show_note(self, nid):
        self.flush()
        ids = self.open_ids()
        if nid not in ids:
            ids.append(nid)
        self.set_open(ids, nid)
        self.draw()

    def close_tab(self, nid):
        self.flush()
        ids = self.open_ids()
        if nid in ids:
            k = ids.index(nid)
            ids.remove(nid)
            cur = self.current()
            if cur == nid:
                cur = ids[min(k, len(ids) - 1)] if ids else None
            self.set_open(ids, cur)
        if notes.is_blank(notes.get_note(self.db, nid)):
            notes.delete_note(self.db, nid)                  # an empty note is not worth keeping
        self.showing = None
        self.draw()
        self.panel.changed(redraw=False)

    def delete_note(self, nid):
        n = notes.get_note(self.db, nid)
        if not notes.is_blank(n) and not ui.confirm(None, "Delete note", f"Delete the note {notes.label(n)}?",
                                                    "Delete"):
            return
        self.close_tab(nid)
        try:
            notes.delete_note(self.db, nid)
        except ValueError:
            pass
        self.draw()
        self.panel.changed(redraw=False)

    def tab_menu(self, nid, pos):
        menu = QMenu(self)
        menu.addAction(icons.qicon("@close", 16), "Close tab", lambda: self.close_tab(nid))
        menu.addAction("Close other tabs", lambda: (self.set_open([nid], nid), self.draw()))
        menu.addSeparator()
        menu.addAction(icons.qicon("@delete", 16, ui.BAD), "Delete note", lambda: self.delete_note(nid))
        menu.exec(pos)

    def all_menu(self):
        menu = QMenu(self)
        all_notes = [n for n in notes.notes(self.db) if not notes.is_blank(n)]
        open_ids = set(self.open_ids())
        for n in all_notes[:30]:
            a = menu.addAction(icons.qicon("@note", 16), notes.label(n), lambda nid=n["id"]: self.show_note(nid))
            a.setCheckable(True)
            a.setChecked(n["id"] in open_ids)
        if not all_notes:
            menu.addAction("No notes yet").setEnabled(False)
        menu.addSeparator()
        menu.addAction(icons.qicon("@add", 16), "New note", self.new_note)
        menu.exec(self.every.mapToGlobal(self.every.rect().bottomLeft()))


class Dots(QWidget):
    """Two small dots down the right edge of the notch, like a phone's page dots:
    top is the checklist, bottom is your notes. Click one, or scroll over them, to switch."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.setFixedSize(12, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Checklist · Notes\nClick a dot, or scroll over the dots, to switch")

    def paintEvent(self, e):
        from PySide6.QtGui import QColor, QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for i in range(2):
            on = i == self.panel.view
            c = QColor(ui.TEXT if on else ui.FAINT)
            p.setBrush(c)
            r = 3.5 if on else 2.5
            p.drawEllipse(QPointF(self.width() / 2, self.height() / 2 + (i - 0.5) * 14), r, r)

    def mousePressEvent(self, e):
        self.panel.show_view(0 if e.position().y() < self.height() / 2 else 1)

    def wheelEvent(self, e):
        self.panel.show_view(1 if e.angleDelta().y() < 0 else 0)
        e.accept()


class ListsPanel(QWidget):
    """The Lists tab: your checklist or your notes, each filling the notch. Scroll or click the dots to switch."""

    NAMES = ("Checklist", "Notes")

    def __init__(self, notch):
        super().__init__()
        self.notch, self.db = notch, notch.db
        self.view = int(self.db.get("notch_lists_view") or 0) % 2
        self.dots = Dots(self)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.checklist, self.notes = ChecklistView(self), NotesView(self)
        self.stack.addWidget(self.checklist)
        self.stack.addWidget(self.notes)
        self.stack.setCurrentIndex(self.view)
        v.addWidget(self.stack)

    @property
    def lid(self):
        return self.checklist.lid

    def wanted_height(self):
        return 2 * self.notch.tile_h + 48

    def show_view(self, i):
        i = max(0, min(1, i))
        if i != self.view:
            self.notes.flush()
            self.view = i
            self.db.set("notch_lists_view", i)
            self.stack.setCurrentIndex(i)
            self.dots.update()

    def step_view(self, down):
        """Scrolling moves between the two views first, then on to the next notch page."""
        if down and self.view == 0:
            self.show_view(1)
            return True
        if not down and self.view == 1:
            self.show_view(0)
            return True
        return False

    def draw(self):
        self.checklist.draw()
        self.notes.draw()

    def changed(self, redraw=True):
        if redraw:
            self.checklist.draw()
        page = getattr(self.notch.app, "pages", {}).get("notes")
        if page is not None and hasattr(page, "refresh"):
            page.refresh()
