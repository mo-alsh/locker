"""Global hotkey (Windows RegisterHotKey on its own small thread)."""
import ctypes
import threading
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

MODS = {"Alt": 1, "Ctrl": 2, "Shift": 4, "Win": 8}
MOD_NOREPEAT = 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
CHOICES = ["Ctrl+Alt+M", "Ctrl+Alt+Space", "Ctrl+Shift+M", "Ctrl+Alt+C"]
DEFAULT = CHOICES[0]


def parse(text):
    *mods, key = text.split("+")
    vk = 0x20 if key == "Space" else ord(key.upper())
    return sum(MODS[m] for m in mods), vk


class GlobalHotkey(QObject):
    pressed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None
        self._tid = 0
        self.ok = False

    def start(self, text):
        """Returns True if Windows accepted the hotkey."""
        self.stop()
        ready = threading.Event()
        mods, vk = parse(text)

        def loop():
            u = ctypes.windll.user32
            self._tid = ctypes.windll.kernel32.GetCurrentThreadId()
            self.ok = bool(u.RegisterHotKey(None, 1, mods | MOD_NOREPEAT, vk))
            msg = wintypes.MSG()
            u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)   # create the queue
            ready.set()
            if not self.ok:
                return
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    self.pressed.emit()
            u.UnregisterHotKey(None, 1)

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()
        ready.wait(2)
        return self.ok

    def stop(self):
        if self._thread and self._thread.is_alive():
            ctypes.windll.user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            self._thread.join(2)
        self._thread = None
