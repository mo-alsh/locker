"""Lists & Notes: checklists you tick off, and notes you write. Both show in the notch too."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QWidget,
)

from ...core import icons, notes, ui


class NotesPage(ui.Page):
    heading = "Lists & Notes"

    def build(self):
        self.lid, self.nid, self.loading = None, None, False

        # -- checklists
        self.pick = QComboBox()
        self.pick.setMinimumWidth(220)
        self.pick.activated.connect(lambda i: self.show_list(self.pick.itemData(i)))
        self.done_text = ui.muted()
        self.items = QListWidget()
        self.items.setMinimumHeight(260)
        self.items.itemChanged.connect(self.item_changed)
        self.items.setToolTip("Tick to mark done. Double-click to change the words.")
        self.new_item = QLineEdit()
        self.new_item.setPlaceholderText("Add a task and press Enter")
        self.new_item.returnPressed.connect(self.add_item)
        self.list_msg = ui.muted()
        self.body.addWidget(ui.card(
            ui.row(self.pick, ui.button("New list", self.new_list), ui.button("Rename", self.rename_list, "ghost"),
                   ui.button("Delete list", self.delete_list, "ghost"), None, self.done_text),
            self.items,
            ui.row(self.new_item, stretch=False),
            ui.row(ui.button("Add", self.add_item, "primary"), ui.button("Remove picked task", self.remove_item, "ghost"),
                   ui.button("Clear done tasks", self.clear_done, "ghost"), self.list_msg),
            heading="Checklists"))
        self.new_item.parentWidget().layout().setStretch(0, 1)

        # -- notes
        self.note_list = QListWidget()
        self.note_list.setFixedWidth(260)
        self.note_list.setMinimumHeight(320)
        self.note_list.currentItemChanged.connect(lambda cur, _: cur and self.open_note(cur.data(Qt.UserRole)))
        self.title = QLineEdit()
        self.title.setPlaceholderText("Title")
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Write anything. It saves as you type.")
        self.saved = ui.muted()
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(600)
        self.wait.timeout.connect(self.save_note)
        self.title.textEdited.connect(lambda *_: self.wait.start())
        self.text.textChanged.connect(lambda: None if self.loading else self.wait.start())
        right = QWidget()
        r = ui.QVBoxLayout(right)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(self.title)
        r.addWidget(self.text, 1)
        r.addWidget(ui.row(ui.button("New note", self.new_note, "primary"), ui.button("Delete note", self.delete_note, "ghost"),
                           self.saved))
        both = QWidget()
        h = QHBoxLayout(both)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)
        h.addWidget(self.note_list)
        h.addWidget(right, 1)
        self.body.addWidget(ui.card(both, heading="Notes"))

    def refresh(self):
        self.draw_lists()
        self.draw_notes()

    # -- checklists --------------------------------------------------------
    def draw_lists(self):
        lists = notes.checklists(self.db)
        if self.lid not in [l["id"] for l in lists]:
            self.lid = lists[0]["id"]
        self.pick.clear()
        for l in lists:
            self.pick.addItem(icons.qicon("@tasks", 16), l["name"], l["id"])
        self.pick.setCurrentIndex([l["id"] for l in lists].index(self.lid))
        self.draw_items()

    def draw_items(self):
        l = notes.get_list(self.db, self.lid)
        self.items.blockSignals(True)
        self.items.clear()
        for i in l["items"]:
            it = QListWidgetItem(i["text"])
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            it.setCheckState(Qt.Checked if i["done"] else Qt.Unchecked)
            it.setData(Qt.UserRole, i["id"])
            if i["done"]:
                it.setForeground(ui.QColor(ui.MUTED))
            self.items.addItem(it)
        self.items.blockSignals(False)
        done, total = notes.progress(l)
        self.done_text.setText(f"{done} of {total} done" if total else "No tasks yet")

    def show_list(self, lid):
        self.lid = lid
        self.draw_lists()

    def item_changed(self, it):
        iid = it.data(Qt.UserRole)
        try:
            notes.toggle(self.db, self.lid, iid, it.checkState() == Qt.Checked)
            notes.edit_item(self.db, self.lid, iid, it.text())
        except ValueError as e:
            self.list_msg.setText(str(e) + ".")
        self.draw_items()
        self.tell_notch()

    def add_item(self):
        try:
            notes.add_item(self.db, self.lid, self.new_item.text())
        except ValueError as e:
            return self.list_msg.setText(str(e) + ".")
        self.new_item.clear()
        self.list_msg.setText("")
        self.draw_items()
        self.tell_notch()

    def remove_item(self):
        it = self.items.currentItem()
        if not it:
            return self.list_msg.setText("Click a task first.")
        notes.remove_item(self.db, self.lid, it.data(Qt.UserRole))
        self.draw_items()
        self.tell_notch()

    def clear_done(self):
        notes.clear_done(self.db, self.lid)
        self.draw_items()
        self.tell_notch()

    def new_list(self):
        name, ok = QInputDialog.getText(self, "New list", "Name for the list:")
        if ok:
            try:
                self.lid = notes.new_list(self.db, name)
            except ValueError as e:
                return self.list_msg.setText(str(e) + ".")
            self.draw_lists()
            self.tell_notch()

    def rename_list(self):
        name, ok = QInputDialog.getText(self, "Rename list", "New name:", text=notes.get_list(self.db, self.lid)["name"])
        if ok:
            try:
                notes.rename_list(self.db, self.lid, name)
            except ValueError as e:
                return self.list_msg.setText(str(e) + ".")
            self.draw_lists()
            self.tell_notch()

    def delete_list(self):
        l = notes.get_list(self.db, self.lid)
        if l["items"] and not ui.confirm(self, "Delete list", f"Delete the list {l['name']} and its {len(l['items'])} tasks?",
                                         "Delete"):
            return
        notes.delete_list(self.db, self.lid)
        self.lid = None
        self.draw_lists()
        self.tell_notch()

    # -- notes -------------------------------------------------------------
    def draw_notes(self):
        self.note_list.blockSignals(True)
        self.note_list.clear()
        for n in notes.notes(self.db):
            it = QListWidgetItem(icons.qicon("@note", 16, ui.MUTED), notes.label(n))
            it.setData(Qt.UserRole, n["id"])
            self.note_list.addItem(it)
            if n["id"] == self.nid:
                self.note_list.setCurrentItem(it)
        self.note_list.blockSignals(False)
        if self.nid is None and self.note_list.count() and not self.text.toPlainText():
            self.note_list.setCurrentRow(0)
            self.open_note(self.note_list.item(0).data(Qt.UserRole))

    def open_note(self, nid):
        if self.wait.isActive():
            self.wait.stop()
            self.save_note()
        try:
            n = notes.get_note(self.db, nid)
        except ValueError:
            return
        self.nid, self.loading = nid, True
        self.title.setText(n["title"])
        self.text.setPlainText(n["text"])
        self.loading = False
        self.saved.setText("")

    def save_note(self):
        try:
            self.nid = notes.save_note(self.db, self.title.text(), self.text.toPlainText(), self.nid)
        except ValueError:
            return
        self.saved.setText("Saved")
        self.draw_notes()
        self.tell_notch()

    def new_note(self):
        if self.wait.isActive():
            self.wait.stop()
            self.save_note()
        self.nid, self.loading = None, True
        self.title.clear()
        self.text.clear()
        self.loading = False
        self.note_list.clearSelection()
        self.saved.setText("New note: start typing.")
        self.title.setFocus()

    def delete_note(self):
        if self.nid is None:
            return self.new_note()
        n = notes.get_note(self.db, self.nid)
        if not ui.confirm(self, "Delete note", f"Delete the note {notes.label(n)}?", "Delete"):
            return
        notes.delete_note(self.db, self.nid)
        self.new_note()
        self.saved.setText("Deleted.")
        self.draw_notes()
        self.tell_notch()

    def tell_notch(self):
        notch = getattr(self.app, "notch", None)
        if notch is not None and hasattr(notch, "refresh_special"):
            notch.refresh_special()


MODULE = {"id": "notes", "title": "Lists & Notes", "icon": "@tasks", "order": 45, "page": NotesPage}
