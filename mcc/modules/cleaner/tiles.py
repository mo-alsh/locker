"""PC widgets for the notch: the Downloads count (it only counts; nothing is moved or deleted),
and live CPU, GPU, memory, network speed, disk space and power."""
import os

from ...core import sysstats, ui
from ...core.paths import downloads_dir
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ...core.tiles import Ring, Tile, hrow, text


class DownloadsTile(Tile):
    heading = "Downloads folder"
    icon = "@download"
    opens = "cleaner"
    every = 60

    def build(self):
        self.big = text("", 22, bold=True)
        self.small = text("Click to open PC Cleaner", 12, ui.MUTED)
        self.lay.addWidget(self.big)
        self.lay.addWidget(self.small)

    def refresh(self):
        try:
            with os.scandir(downloads_dir()) as it:
                n = sum(1 for e in it if e.is_file())
            self.big.setText(f"{n} loose file" + ("" if n == 1 else "s"))
        except OSError:
            self.big.setText("Not found")


def level_color(pct):
    """Lime when it is easy going, amber when busy, red when nearly full."""
    if pct is None:
        return ui.MUTED
    return ui.BAD if pct >= 90 else ui.WARN if pct >= 70 else ui.LIME


class MeterTile(Tile):
    """A ring with a percentage, a big line and a small line beside it."""
    every = 2

    def build(self):
        self.ring = Ring(52)
        self.big = text("", 18, bold=True)
        self.small = text("", 12, ui.MUTED)
        col = QWidget()
        v = QVBoxLayout(col)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        v.addWidget(self.big)
        v.addWidget(self.small)
        self.lay.addWidget(hrow(self.ring, col, spacing=12))

    def display(self, pct, big, small):
        self.ring.set((pct or 0) / 100, "–" if pct is None else f"{pct:.0f}%", level_color(pct))
        self.big.setText(big)
        self.small.setText(small)

    def refresh(self):
        try:
            self.read()
        except Exception:
            self.display(None, "Not available", "Windows did not share this")


class CpuTile(MeterTile):
    heading, icon = "CPU", "@chip"

    def read(self):
        p = sysstats.latest()["cpu"]
        self.display(p, "Processor" if p is None else f"{p:.0f}% busy", f"{os.cpu_count() or '?'} threads")


class GpuTile(MeterTile):
    heading, icon = "GPU", "@monitor"

    def read(self):
        p = sysstats.latest()["gpu"]
        self.display(p, "Graphics" if p is None else f"{p:.0f}% busy", "3D and video work")


class RamTile(MeterTile):
    heading, icon = "Memory", "@apps"

    def read(self):
        s = sysstats.latest()
        used, total = s["ram_used"], s["ram_total"]
        self.display(s["ram"], f"{used:.1f} GB used" if used is not None else "Memory",
                  f"of {total:.0f} GB" if total else "")


class DiskTile(MeterTile):
    heading, icon = "Disk space", "@archive"
    every = 30

    def read(self):
        d = sysstats.disk()
        if d is None:
            return self.display(None, "Not found", "")
        free, total, used = d
        self.display(used, f"{sysstats.size(free)} free", f"of {sysstats.size(total)} on {os.environ.get('SystemDrive', 'C:')}")


class PowerTile(MeterTile):
    heading, icon = "Power", "@power"
    every = 10

    def read(self):
        p = sysstats.power()
        if p["battery"] is None:                    # a desktop PC
            self.ring.set(1.0, "AC", ui.LIME)
            self.big.setText("Plugged in")
            self.small.setText("No battery")
            return
        b = p["battery"]
        self.ring.set(b / 100, f"{b}%", ui.BAD if b <= 15 and not p["plugged"] else ui.WARN if b <= 30 and not p["plugged"] else ui.LIME)
        if p["plugged"]:
            self.big.setText("Charging" if p["charging"] or b < 100 else "Full")
            self.small.setText("Plugged in" + (", battery saver on" if p["saver"] else ""))
        else:
            left = p["minutes_left"]
            self.big.setText("On battery")
            self.small.setText((f"{left // 60}h {left % 60}m left" if left else "Working out time left")
                               + (", saver on" if p["saver"] else ""))


class NetTile(Tile):
    """How fast your Wi-Fi or cable is moving data right now."""
    heading, icon = "Wi-Fi / network", "@sync"
    every = 2

    def build(self):
        self.down = text("", 18, bold=True)
        self.up = text("", 13, ui.MUTED)
        self.lay.addWidget(self.down)
        self.lay.addWidget(self.up)

    def refresh(self):
        try:
            s = sysstats.latest()
        except Exception:
            s = {"down": None, "up": None}
        self.down.setText(f"↓ {sysstats.speed(s['down'])}")
        self.up.setText(f"↑ {sysstats.speed(s['up'])}  upload")


PC_WIDGETS = ["pc.cpu", "pc.gpu", "pc.ram", "pc.net", "pc.disk", "pc.power"]

WIDGETS = [
    {"id": "cleaner.downloads", "title": "Downloads file count", "icon": "@download", "make": DownloadsTile},
    {"id": "pc.cpu", "title": "CPU use", "icon": "@chip", "make": CpuTile},
    {"id": "pc.gpu", "title": "GPU use", "icon": "@monitor", "make": GpuTile},
    {"id": "pc.ram", "title": "Memory use", "icon": "@apps", "make": RamTile},
    {"id": "pc.net", "title": "Wi-Fi / network speed", "icon": "@sync", "make": NetTile},
    {"id": "pc.disk", "title": "Disk space", "icon": "@archive", "make": DiskTile},
    {"id": "pc.power", "title": "Power and battery", "icon": "@power", "make": PowerTile},
]
