"""Draws Locker's padlock icon into an .ico file: python packaging/make_icon.py <out.ico>"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from mcc.app import make_icon  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "build/locker.ico")
out.parent.mkdir(parents=True, exist_ok=True)
if not make_icon(256).pixmap(256, 256).save(str(out), "ICO"):
    sys.exit("Could not save the icon")
print(f"Icon saved to {out}")
