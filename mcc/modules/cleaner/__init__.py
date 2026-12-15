import os
import subprocess
from collections import Counter
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHeaderView, QTreeWidget, QTreeWidgetItem,
)

from ...core import ui
from ...core.paths import downloads_dir
from . import logic


class Scan(QThread):
    done = Signal(object)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn, self.stop = fn, False

    def run(self):
        try:
            self.done.emit(self.fn(lambda: self.stop))
        except Exception as e:
            self.done.emit(e)


class CleanerPage(ui.Page):
    heading = "PC Cleaner"

    def build(self):
        logic.setup(self.db)
        self.root = downloads_dir()
        self.auto = QCheckBox("Sort Downloads automatically every 10 minutes (files older than 5 minutes)")
        self.auto.setChecked(self.db.get("auto_sort", False))
        self.auto.clicked.connect(self.set_auto)
        self.sort_msg = ui.muted(f"Folder: {self.root}")
        self.body.addWidget(ui.card(
            ui.row(ui.button("Sort Downloads now", self.sort, "big"), ui.button("Undo last sort", self.undo)),
            self.auto, self.sort_msg,
            ui.muted("Sorting only moves files into folders like Documents and Images. Shortcuts and unfinished downloads are skipped."),
            heading="Downloads"))

        self.where = QComboBox()
        home = Path.home()
        for name in ("Downloads", "Documents", "Videos", "Pictures", "Desktop"):
            path = self.root if name == "Downloads" else home / name
            if path.exists():
                self.where.addItem(name, str(path))
        self.where.addItem("My whole user folder", str(home))
        self.scan_msg = ui.muted("Pick a place and scan. Nothing is ever deleted without asking you first.")
        self.large_b = ui.button("Find large files", lambda: self.scan("large"), "primary")
        self.dup_b = ui.button("Find duplicates", lambda: self.scan("dup"), "primary")
        self.stop_b = ui.button("Stop", self.stop)
        self.stop_b.hide()
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["File", "Size", "Folder"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.setColumnWidth(2, 320)
        self.tree.setMinimumHeight(320)
        self.tree.itemChanged.connect(self.count)
        self.tree.itemDoubleClicked.connect(self.reveal)
        self.del_b = ui.button("Move ticked to Recycle Bin…", self.delete, "danger")
        self.picked = ui.muted()
        self.body.addWidget(ui.card(
            ui.row(self.where, ui.button("Other folder…", self.choose), self.large_b, self.dup_b, self.stop_b),
            self.scan_msg, self.tree, ui.row(self.del_b, self.picked),
            ui.muted("Double-click a file to see it in File Explorer."), heading="Large files and duplicates"))
        self.thread_, self.groups, self.mode = None, [], ""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.auto_sort)
        self.timer.start(10 * 60 * 1000)
        self.count()

    # -- sorting --------------------------------------------------------
    def _report(self, verb, n, problems):
        self.sort_msg.setText(f"{verb} {n} file(s)." + ("\n" + "\n".join(problems[:8]) if problems else ""))

    def sort(self):
        plan = logic.plan_sort(self.root)
        if not plan:
            self.sort_msg.setText("Downloads is already tidy.")
            return
        lines = "\n".join(f"{n}  →  {folder}" for folder, n in Counter(f.name for _, f in plan).most_common())
        if ui.confirm(self, "Sort Downloads", f"Move {len(plan)} files?\n\n{lines}", "Move them",
                      "\n".join(f"{s.name}  →  {f.name}" for s, f in plan)):
            self._report("Moved", *logic.run_sort(self.db, plan))
            self.db.set("sorted_once", True)

    def undo(self):
        n = self.db.value("SELECT COUNT(*) FROM moves WHERE batch=(SELECT batch FROM moves ORDER BY id DESC LIMIT 1)", default=0)
        if not n:
            self.sort_msg.setText("Nothing to undo.")
        elif ui.confirm(self, "Undo last sort", f"Put {n} file(s) back where they were?", "Put back"):
            self._report("Put back", *logic.undo_sort(self.db))

    def set_auto(self, on):
        self.db.set("auto_sort", on)
        self.sort_msg.setText("Auto sort is on. The first run is in up to 10 minutes, and you can undo it."
                              if on else "Auto sort is off.")

    def auto_sort(self):
        if self.db.get("auto_sort", False):
            plan = logic.plan_sort(self.root, min_age=300)
            if plan:
                n, problems = logic.run_sort(self.db, plan)
                self._report("Auto sort moved", n, problems)

    # -- scanning -------------------------------------------------------
    def choose(self):
        d = QFileDialog.getExistingDirectory(self, "Choose a folder", str(Path.home()))
        if d:
            self.where.addItem(d, d)
            self.where.setCurrentIndex(self.where.count() - 1)

    def scan(self, mode):
        if self.thread_:
            return
        root = self.where.currentData()
        self.mode = mode
        fn = (lambda stop: logic.large_files(root, stop=stop)) if mode == "large" else (lambda stop: logic.duplicates(root, stop=stop))
        self.tree.clear()
        self.groups = []
        self.scan_msg.setText("Scanning… you can keep using the app.")
        self._busy(True)
        self.thread_ = Scan(fn, self)
        self.thread_.done.connect(self.show_result)
        self.thread_.start()

    def _busy(self, on):
        self.large_b.setEnabled(not on)
        self.dup_b.setEnabled(not on)
        self.del_b.setEnabled(not on)
        self.stop_b.setVisible(on)

    def stop(self):
        if self.thread_:
            self.thread_.stop = True

    def _item(self, parent, path, size):
        it = QTreeWidgetItem(parent, [os.path.basename(path), logic.size_text(size), os.path.dirname(path)])
        it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
        it.setCheckState(0, Qt.Unchecked)
        it.setData(0, Qt.UserRole, (path, size))
        it.setToolTip(0, path)

    def show_result(self, result):
        stopped = self.thread_.stop
        self.thread_.wait()
        self.thread_ = None
        self._busy(False)
        if isinstance(result, Exception):
            self.scan_msg.setText(f"The scan failed: {result}")
            return
        self.tree.blockSignals(True)
        if self.mode == "large":
            for path, size in result:
                self._item(self.tree, path, size)
            text = f"{len(result)} files of 100 MB or more, {logic.size_text(sum(s for _, s in result))} in total."
        else:
            self.groups = result
            for size, paths in result[:200]:
                top = QTreeWidgetItem(self.tree, [f"{len(paths)} identical copies", logic.size_text(size), ""])
                for p in paths:
                    self._item(top, p, size)
                top.setExpanded(True)
            text = f"{len(result)} sets of identical files. Extra copies use {logic.size_text(sum(s * (len(p) - 1) for s, p in result))}."
        self.tree.blockSignals(False)
        self.scan_msg.setText(("Stopped early. " if stopped else "") + text)
        self.count()

    def ticked(self):
        out, stack = [], [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while stack:
            it = stack.pop()
            stack += [it.child(i) for i in range(it.childCount())]
            data = it.data(0, Qt.UserRole)
            if data and it.checkState(0) == Qt.Checked:
                out.append((it, data[0], data[1]))
        return out

    def count(self, *_):
        t = self.ticked()
        self.picked.setText(f"{len(t)} ticked, {logic.size_text(sum(s for _, _, s in t))}" if t else "Nothing ticked")

    def reveal(self, it, *_):
        data = it.data(0, Qt.UserRole)
        if data:
            subprocess.Popen(f'explorer /select,"{os.path.normpath(data[0])}"')

    def delete(self):
        t = self.ticked()
        if not t:
            return
        paths = [p for _, p, _ in t]
        if self.mode == "dup" and not logic.keeps_one(self.groups, paths):
            ui.tell(self, "Keep one copy", "You ticked every copy of a file. Untick at least one copy in each set.")
            return
        shown = "\n".join(paths[:10]) + (f"\n…and {len(paths) - 10} more (see details)" if len(paths) > 10 else "")
        if not ui.confirm(self, "Move to Recycle Bin?",
                          f"Move {len(paths)} file(s), {logic.size_text(sum(s for _, _, s in t))}, to the Recycle Bin?\n\n{shown}",
                          "Move to Recycle Bin", "\n".join(paths)):
            return
        done, problems = logic.recycle(paths)
        gone = set(done)
        for it, p, _ in t:
            if p in gone:
                parent = it.parent() or self.tree.invisibleRootItem()
                parent.removeChild(it)
        self.groups = [(s, [p for p in ps if p not in gone]) for s, ps in self.groups]
        self.scan_msg.setText(f"Moved {len(done)} file(s) to the Recycle Bin." + ("\n" + "\n".join(problems[:8]) if problems else ""))
        self.count()

    def shutdown(self):
        if self.thread_:
            self.thread_.stop = True
            self.thread_.wait(5000)


from .tiles import WIDGETS  # noqa: E402

MODULE = {"id": "cleaner", "title": "PC Cleaner", "icon": "@broom", "order": 50, "page": CleanerPage, "widgets": WIDGETS}
