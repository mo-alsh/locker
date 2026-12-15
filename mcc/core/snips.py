"""Snip & save: start the Windows snip, then save the snip you take to your Snips folder."""
import os
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication

WAIT_MS = 2 * 60 * 1000          # stop waiting if no snip is taken within 2 minutes


def folder():
    """Pictures\\Snips in your user folder (made if it is not there)."""
    path = Path.home() / "Pictures" / "Snips"
    path.mkdir(parents=True, exist_ok=True)
    return path


def new_path(base=None, now=None):
    base = Path(base or folder())
    stamp = f"{now or datetime.now():%Y-%m-%d %H-%M-%S}"
    path, n = base / f"Snip {stamp}.png", 2
    while path.exists():
        path, n = base / f"Snip {stamp} ({n}).png", n + 1
    return path


class Saver(QObject):
    """Waits for the next picture on the clipboard and saves it."""
    saved = Signal(str)

    def __init__(self):
        super().__init__()
        self.waiting = False
        self.give_up = QTimer(self)
        self.give_up.setSingleShot(True)
        self.give_up.setInterval(WAIT_MS)
        self.give_up.timeout.connect(self.stop)
        QGuiApplication.clipboard().dataChanged.connect(self.changed)

    def start(self):
        self.waiting = True
        self.give_up.start()

    def stop(self):
        self.waiting = False
        self.give_up.stop()

    def changed(self):
        if not self.waiting:
            return
        clip = QGuiApplication.clipboard()
        if not clip.mimeData().hasImage():
            return
        image = clip.image()
        if image.isNull():
            return
        self.stop()
        path = new_path()
        if image.save(str(path), "PNG"):
            self.saved.emit(str(path))


_saver = None


def saver():
    global _saver
    if _saver is None:
        _saver = Saver()
    return _saver


def open_folder():
    os.startfile(str(folder()))
