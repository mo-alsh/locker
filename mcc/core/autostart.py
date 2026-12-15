"""'Start with my PC' setting: one value in the current user's Run key."""
import sys
import winreg
from pathlib import Path

from .paths import APP_DIR, FROZEN

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "Locker"


def command():
    if FROZEN:                                       # Locker.exe
        return f'"{sys.executable}" --hidden'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pyw}" "{APP_DIR / "launch.pyw"}" --hidden'


def is_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, NAME)
            return True
    except OSError:
        return False


def set_enabled(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(k, NAME)
            except OSError:
                pass
