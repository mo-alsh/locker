"""Tests use a throwaway data folder and no real windows."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["MCC_DATA"] = tempfile.mkdtemp(prefix="mcc-test-")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

@pytest.fixture(autouse=True)
def no_real_media(monkeypatch):
    """Tests never touch your real music or volume."""
    from mcc.core import media
    monkeypatch.setattr(media.Player, "poll", lambda self: None)
    monkeypatch.setattr(media.Player, "do", lambda self, *a, **k: None)
    monkeypatch.setattr(media, "volume", lambda: (50, False))
    monkeypatch.setattr(media, "set_volume", lambda p: None)
    monkeypatch.setattr(media, "set_mute", lambda m: None)


@pytest.fixture
def db():
    from mcc.core.db import Database
    return Database(":memory:")


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def make_page(qapp, db):
    """Build any module page with a stand-in for the main window."""
    class App:
        notes = []

        def __init__(self):
            self.db = db

        def notify(self, *a):
            self.notes.append(a)

        def show_page(self, *_):
            pass

        def quit(self):
            pass

        def apply_hotkey(self):
            return True

    keep = []

    def make(cls):
        page = cls(App())
        page.refresh()
        keep.append(page)
        return page

    yield make
