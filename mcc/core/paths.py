"""Where things live on disk."""
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)                    # running as Locker.exe
APP_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parents[2]

# Kept outside AppData on purpose, so every launcher sees the same files.
HOME_DIR = Path.home() / ".locker"
OLD_DATA = Path.home() / ".mos-command-center" / "data"   # from before the app was called Locker
RESET_FLAG = "factory-reset-requested"


def data_dir() -> Path:
    d = Path(os.environ.get("MCC_DATA") or HOME_DIR / "data")
    d.mkdir(parents=True, exist_ok=True)
    return d


def prepare():
    """Runs once at start, before anything opens the data folder.
    Finishes a factory reset you asked for, or brings your data over from before the rename.
    Returns "reset", "copied" or None."""
    if os.environ.get("MCC_DATA"):
        return None
    d = HOME_DIR / "data"
    flag = HOME_DIR / RESET_FLAG
    if flag.exists():
        if d.exists():
            backup = HOME_DIR / f"backup {datetime.now():%Y-%m-%d %H-%M}"
            for _ in range(40):                         # the closing copy of Locker may still hold a file
                try:
                    d.rename(backup)
                    break
                except OSError:
                    time.sleep(0.25)
            else:
                return None
        flag.unlink(missing_ok=True)
        return "reset"
    if not d.exists() and (OLD_DATA / "mcc.db").exists():
        try:
            shutil.copytree(OLD_DATA, d, ignore=shutil.ignore_patterns("*.log"))
            return "copied"                             # copied, never moved: the old folder stays as it was
        except OSError:
            logging.exception("Could not copy the old data")
            shutil.rmtree(d, ignore_errors=True)
    return None


def ask_factory_reset():
    """Marks the data folder to be put aside next time Locker starts."""
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    (HOME_DIR / RESET_FLAG).write_text("Locker moves your data into a backup folder at its next start.\n")


def downloads_dir() -> Path:
    """The real Downloads folder, even if it was moved to another drive."""
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as k:
            raw, _ = winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")
            return Path(os.path.expandvars(raw))
    except OSError:
        return Path.home() / "Downloads"
