"""The notch: a small pill at the top of the screen that opens into pages of
widgets and shortcuts. It never takes the keyboard away from the app you are
using, so Copy, Paste and other key shortcuts go to that app."""
import ctypes
import logging
import os
import time
from ctypes import wintypes
from datetime import datetime

from PySide6.QtCore import QAbstractAnimation, QEasingCurve,QPropertyAnimation, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QStackedWidget,
    QVBoxLayout, QWidget,
)

from ...core import icons, registry, shortcuts, snips, sysstats, textgrab, timers, ui
from ...core import tiles as tilekit
from ...core.tiles import Tile, text
from . import logic
from .music import MusicPanel
from .pages import AppsPanel, ListsPanel

PAD, HEAD, GAP = 12, 32, 8
FLOAT_GAP = 8                                   # space above the notch when it floats
OPEN_MS, CLOSE_MS = 380, 260                    # how long opening and closing take
STAT_SECONDS = 4                                # each PC stat shows this long in the pill
HIDDEN_H = 6                                    # height of the invisible strip when the pill is hidden
HOVER_MS, LEAVE_MS = 180, 80                    # open after a short hover, close almost at once

TILE_BG, TILE_LINE, TILE_HOVER = ui.TILE, ui.TILE_LINE, ui.TILE_HOVER
ROUND = " min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px;"

def style(opacity=100):
    """The notch's look. `opacity` (percent) makes the tiles see-through too, but never the text."""
    a = opacity / 100

    def bg(c):
        return ui.rgba(c, a)
    return f"""
#tile {{ background: transparent; border: none; }}
#missing {{ background: {bg(TILE_BG)}; border: 1px dashed {ui.LINE2}; border-radius: 18px; color: {ui.MUTED}; font-size: 12px; }}
QPushButton#tbtn {{ background: {bg(ui.TILE_LINE)}; border: none; border-radius: 12px; padding: 4px 12px;
    font-size: 12px; min-height: 0; }}
QPushButton#tbtn:hover {{ background: {bg(ui.CHIP_HOVER)}; }}
QPushButton#ticon {{ background: {bg(ui.TILE_LINE)}; border: none; border-radius: 15px; padding: 0; color: {ui.TEXT};{ROUND} }}
QPushButton#ticon:hover {{ background: {bg(ui.TILE_EDGE)}; }}
QPushButton#tmain {{ background: {ui.LIME}; border: none; border-radius: 15px; padding: 0; color: #111;{ROUND} }}
QPushButton#tmain:hover {{ background: #e4ff6e; }}
QPushButton#shortcut {{ background: transparent; border: none; padding: 0; min-height: 0; color: {ui.TEXT}; }}
QPushButton#tab {{ background: transparent; border: none; border-radius: 10px; padding: 3px 10px; color: {ui.TAB_TEXT};
    font-size: 12px; min-height: 0; }}
QPushButton#tab:checked {{ color: {ui.TEXT}; background: {bg(ui.TAB_ON)}; }}
QPushButton#tab:hover {{ color: {ui.TEXT}; }}
QPushButton#gear {{ background: transparent; border: none; border-radius: 12px; color: {ui.TAB_TEXT}; padding: 0; min-height: 0; }}
QPushButton#gear:hover {{ color: {ui.TEXT}; background: {bg(ui.TAB_ON)}; }}
QPushButton#chip {{ background: {bg(ui.TILE_LINE)}; border: none; border-radius: 9px; padding: 1px 9px;
    font-size: 11px; font-weight: 600; min-height: 0; }}
QPushButton#chip:hover {{ background: {bg(ui.TILE_EDGE)}; }}
QPushButton#app {{ background: transparent; border: none; padding: 0; min-height: 70px; max-height: 70px; }}
QLineEdit#notchinput, QLineEdit#notetitle {{ background: {bg(ui.TILE_LINE)}; border: 1px solid transparent;
    border-radius: 10px; padding: 5px 10px; min-height: 0; font-size: 13px; }}
QLineEdit#notchinput:focus, QLineEdit#notetitle:focus {{ border-color: {ui.ACCENT}; }}
QLineEdit#notetitle {{ background: transparent; font-size: 16px; font-weight: 600; padding: 2px 4px; }}
QPlainTextEdit#notebody {{ background: transparent; border: none; font-size: 14px; padding: 0; }}
QPushButton#notetab {{ background: transparent; border: none; border-radius: 9px; padding: 0; min-height: 0; text-align: left; }}
QPushButton#notetab:checked {{ background: {bg(ui.TILE_LINE)}; }}
QPushButton#notetab:hover {{ background: {bg(ui.TAB_ON)}; }}
QPushButton#tabx {{ font-family: "Segoe MDL2 Assets"; font-size: 8px; color: {ui.MUTED}; background: transparent; border: none;
    border-radius: 8px; padding: 0; min-width: 16px; max-width: 16px; min-height: 16px; max-height: 16px; }}
QPushButton#tabx:hover {{ background: {bg(ui.TILE_EDGE)}; color: {ui.TEXT}; }}
QPushButton#task {{ background: transparent; border: none; border-radius: 8px; padding: 0; min-height: 28px; max-height: 28px; text-align: left; }}
QPushButton#task:hover {{ background: {bg(ui.TILE_LINE)}; }}
QToolTip {{ background: {ui.TAB_ON}; color: {ui.TEXT}; border: 1px solid {ui.TILE_EDGE}; padding: 5px; border-radius: 6px; }}
"""


STYLE = style()

# -- Windows helpers -----------------------------------------------------
user32 = ctypes.windll.user32
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.MonitorFromWindow.restype = ctypes.c_void_p
user32.MonitorFromWindow.argtypes = [ctypes.c_void_p, wintypes.DWORD]
user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)]
user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
user32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_uint]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CAPTION, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = 0x00C00000, 0x08000000, 0x80


def fullscreen_app_over(own):
    """True when another app fills the whole screen the notch is on."""
    fg = user32.GetForegroundWindow()
    if not fg or fg == own:
        return False
    cls = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(fg, cls, 64)
    if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return False
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    if pid.value == os.getpid() or user32.GetWindowLongW(fg, GWL_STYLE) & WS_CAPTION == WS_CAPTION:
        return False
    mon = user32.MonitorFromWindow(fg, 2)
    if mon != user32.MonitorFromWindow(own, 2):
        return False
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(mi)
    user32.GetMonitorInfoW(mon, ctypes.byref(mi))
    r, m = wintypes.RECT(), mi.rcMonitor
    user32.GetWindowRect(fg, ctypes.byref(r))
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


# -- pieces --------------------------------------------------------------
TIP_MS = 750                                     # hover this long to see what a shortcut is


class HoverTip(QLabel):
    """A small dark label under a shortcut saying what it is, like a website's hover text.
    It never takes focus, so the app you are using keeps the keyboard."""

    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet(f"background:{ui.TAB_ON};color:{ui.TEXT};border:1px solid {ui.LINE2};border-radius:8px;"
                           "padding:5px 10px;font-size:12px;")
        self.setTextFormat(Qt.RichText)

    def show_for(self, widget, name, detail=""):
        extra = f"<br><span style='color:{ui.MUTED};font-size:11px'>{detail}</span>" if detail and detail != name else ""
        self.setText(f"<b>{name}</b>{extra}")
        self.adjustSize()
        below = widget.mapToGlobal(widget.rect().bottomLeft())
        x = below.x() + (widget.width() - self.width()) // 2
        scr = QGuiApplication.screenAt(below) or QGuiApplication.primaryScreen()
        area = scr.availableGeometry()
        x = max(area.left() + 4, min(x, area.right() - self.width() - 4))
        self.move(x, below.y() + 6)
        self.show()
        self.raise_()


_tip = None


def hover_tip():
    global _tip
    if _tip is None:
        _tip = HoverTip()
    return _tip


class ShortcutButton(QPushButton):
    def __init__(self, sc, run, show_name=False):
        super().__init__()
        self.sc = sc
        self.setObjectName("shortcut")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(TIP_MS)
        self.wait.timeout.connect(lambda: hover_tip().show_for(self, sc["name"], shortcuts.describe(sc)))
        self.pressed.connect(self.hide_tip)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        l = QVBoxLayout(self)
        l.setContentsMargins(4, 6, 4, 6)
        l.setSpacing(0)
        icon = icons.label(sc["icon"], 24)               # just the symbol, like a phone's quick settings
        icon.setAttribute(Qt.WA_TransparentForMouseEvents)
        l.addWidget(icon)
        if show_name:
            name = text(sc["name"], 11, ui.MUTED)
            name.setAlignment(Qt.AlignCenter)
            name.setAttribute(Qt.WA_TransparentForMouseEvents)
            l.addWidget(name)
        self.clicked.connect(lambda *_: run(sc))

    def paintEvent(self, e):
        if self.isDown():
            tilekit.paint_panel(self, ui.SEL, ui.ACCENT)
        elif self.underMouse():
            tilekit.paint_panel(self, ui.TILE_HOVER, ui.LINE2)
        else:
            tilekit.paint_panel(self, ui.TILE, ui.TILE_LINE)

    def enterEvent(self, e):
        self.wait.start()
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hide_tip()
        self.update()
        super().leaveEvent(e)

    def hideEvent(self, e):
        self.hide_tip()
        super().hideEvent(e)

    def hide_tip(self):
        self.wait.stop()
        if _tip is not None:
            _tip.hide()


def missing(what):
    w = QLabel(f"{what}\nis not available")
    w.setObjectName("missing")
    w.setAlignment(Qt.AlignCenter)
    return w


class Grip(QWidget):
    """The little handle on the right of the pill. Resting on it never opens the notch,
    and dragging it slides the pill left or right along the top of the screen."""
    WIDTH = 22

    def __init__(self, notch):
        super().__init__(notch)
        self.notch, self.start = notch, None
        self.setCursor(Qt.SizeHorCursor)
        self.setToolTip("Drag to move the pill left or right")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ui.TEXT if self.underMouse() or self.start else ui.MUTED))
        cx, cy, gap = self.width() / 2 - 2, self.height() / 2, 4.5
        for dx in (-gap / 2, gap / 2):
            for dy in (-gap, 0, gap):
                p.drawEllipse(QRectF(cx + dx - 1.2, cy + dy - 1.2, 2.4, 2.4))

    def enterEvent(self, e):
        self.notch.hover.stop()                    # resting here never opens the notch
        self.update()

    def leaveEvent(self, e):
        self.update()
        if not self.start and not self.notch.expanded and self.notch.cfg["open_on"] == "Hover"                 and self.notch.geometry().contains(QCursor.pos()):
            self.notch.hover.start()               # back onto the pill itself

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.start = (e.globalPosition().x(), self.notch.cfg.get("x_offset", 0))
            self.notch.hover.stop()

    def mouseMoveEvent(self, e):
        if self.start:
            x0, off0 = self.start
            self.notch.cfg["x_offset"] = self.notch.clamp_offset(round(off0 + e.globalPosition().x() - x0))
            self.notch.place(animate=False)

    def mouseReleaseEvent(self, e):
        if self.start:
            self.start = None
            saved = logic.config(self.notch.db)
            saved["x_offset"] = self.notch.cfg["x_offset"]
            self.notch.db.set(logic.KEY, saved)
            self.update()


class Notch(QWidget):
    def __init__(self, app):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.app, self.db = app, app.db
        self.setWindowTitle("Locker notch")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(STYLE)
        self.expanded, self.page, self.ticks = False, 0, 0
        self.page_tiles, self.page_heights, self.panels = [], [], []
        self.flash, self.flash_left, self.away_ms = "", 0, 0
        self.stat_i, self.stat_left, self.stat_now, self.showing_stats = 0, STAT_SECONDS, {}, False
        self.typing, self.gave_from = False, None

        self.pill = QLabel(self)
        self.pill.setAlignment(Qt.AlignCenter)
        self.pill.setStyleSheet("font-size:13px;font-weight:600;")
        self.pill.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.grip = Grip(self)

        self.body = QWidget(self)
        self.body.hide()
        v = QVBoxLayout(self.body)
        v.setContentsMargins(PAD, 6, PAD, PAD)
        v.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(4)
        self.tab_row = QHBoxLayout()
        self.tab_row.setSpacing(2)
        head.addLayout(self.tab_row)
        head.addStretch()
        self.live = QLabel()                    # running study session and timer, while open
        self.live.setStyleSheet("font-size:13px;font-weight:600;padding-right:8px;")
        head.addWidget(self.live)
        self.head_time = text("", 13, ui.MUTED)
        gear = QPushButton(icons.glyph("@settings"))
        gear.setObjectName("gear")
        gear.setFont(icons.font(13))
        gear.setFixedSize(26, 24)
        gear.setToolTip("Customise the notch")
        gear.setFocusPolicy(Qt.NoFocus)
        gear.setCursor(Qt.PointingHandCursor)
        gear.clicked.connect(self.customise)
        head.addWidget(self.head_time)
        head.addWidget(gear)
        v.addLayout(head)
        self.stack = QStackedWidget()
        v.addWidget(self.stack, 1)

        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(OPEN_MS)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.fade = QGraphicsOpacityEffect(self.body)
        self.fade.setOpacity(1.0)
        self.body.setGraphicsEffect(self.fade)
        self.fade_anim = QPropertyAnimation(self.fade, b"opacity", self)
        self.fade_anim.setDuration(OPEN_MS)
        self.fade_anim.setEasingCurve(QEasingCurve.InOutQuad)
        self.fade_anim.finished.connect(lambda: self.fade.setEnabled(self.fade.opacity() < 1))
        self.anim.finished.connect(self.settled)
        self.hover = QTimer(self)
        self.hover.setSingleShot(True)
        self.hover.setInterval(HOVER_MS)
        self.hover.timeout.connect(lambda: None if self.grip.underMouse() else self.expand())
        self.watch = QTimer(self)
        self.watch.setInterval(40)
        self.watch.timeout.connect(self.check_leave)
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(1000)
        self.fs = QTimer(self)
        self.fs.setInterval(1500)
        self.fs.timeout.connect(self.check_fullscreen)
        timers.service(self.db).done.connect(self.timer_done)
        snips.saver().saved.connect(self.snip_saved)
        grab = textgrab.grabber()
        grab.copied.connect(self.text_copied)
        grab.nothing.connect(lambda: self.app.notify("Text extractor", "No text found in that snip."))
        grab.failed.connect(lambda why: self.app.notify("Text extractor", why))
        QGuiApplication.primaryScreen().geometryChanged.connect(lambda *_: self.place(animate=False))
        self.reload()

    # -- building ---------------------------------------------------------
    def reload(self):
        """Read the saved layout again and rebuild the pages."""
        self.cfg = logic.config(self.db)
        self.open_w, self.tile_h = logic.dims(self.cfg["size"])
        self.pill_h, font, self.pill_pad = logic.pill_dims(self.cfg["pill_size"])
        self.pill.setStyleSheet(f"font-size:{font}px;font-weight:600;")
        tilekit.ALPHA[0] = self.cfg["opacity"] / 100
        self.setStyleSheet(style(self.cfg["opacity"]))      # also picks up a new theme colour
        self.build_pages()
        self.update()
        self.update_pill()
        if self.cfg["enabled"]:
            self.place(animate=False)
            self.show_notch()
            self.fs.start()
        else:
            self.fs.stop()
            self.collapse()
            self.hide()

    def build_pages(self):
        for panel in getattr(self, "panels", []):    # the Lists dots live on the notch itself, so remove them too
            dots = getattr(panel, "dots", None)
            if dots is not None:
                dots.hide()
                dots.deleteLater()
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        if self.typing:
            self.end_typing()
        while self.tab_row.count():
            self.tab_row.takeAt(0).widget().deleteLater()
        self.page_tiles, self.page_heights, self.panels = [], [], []
        widgets, scs = registry.widgets(self.db), shortcuts.all_shortcuts(self.db)
        for i, p in enumerate(self.cfg["pages"]):
            special = logic.kind(p)
            if special:
                try:
                    panel = {"apps": AppsPanel, "lists": ListsPanel, "music": MusicPanel}[special](self)
                except Exception:
                    logging.exception("Notch page %s failed", special)
                    panel = missing(p["name"])
                    panel.wanted_height = lambda: self.tile_h
                self.stack.addWidget(panel)
                self.panels.append(panel)
                self.page_tiles.append([])
                self.page_heights.append(panel.wanted_height)
                self.add_tab(i, p)
                continue
            holder = QWidget()
            g = QGridLayout(holder)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(GAP)
            for c in range(logic.COLS):
                g.setColumnStretch(c, 1)
            tiles = []
            placed, _ = logic.place(p["items"])
            for item, r, c, s in placed:
                w = self.make(item, widgets, scs)
                w.setFixedHeight(self.tile_h)
                g.addWidget(w, r, c, 1, s)
                if isinstance(w, Tile):
                    tiles.append(w)
            if not placed:
                note = text("This page is empty. Click ⚙ Customise to add widgets and shortcuts.", 13, ui.MUTED)
                note.setAlignment(Qt.AlignCenter)
                note.setFixedHeight(self.tile_h)
                g.addWidget(note, 0, 0, 1, logic.COLS)
            self.stack.addWidget(holder)
            self.page_tiles.append(tiles)
            rows = logic.rows_used(p["items"])
            self.page_heights.append(lambda rows=rows: rows * self.tile_h + (rows - 1) * GAP)
            self.add_tab(i, p)
        self.go(min(self.page, self.stack.count() - 1), animate=False)

    def add_tab(self, i, p):
        b = QPushButton(p["name"])
        b.setObjectName("tab")
        b.setCheckable(True)
        b.setFocusPolicy(Qt.NoFocus)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=0, i=i: self.go(i))
        self.tab_row.addWidget(b)
        dots = getattr(self.stack.widget(i), "dots", None)
        if dots is not None:                        # the Lists page: two dots on the right edge of the notch
            dots.setParent(self.body)
            dots.hide()

    def place_dots(self):
        """Shows the Lists page's dots on the notch's right edge, beside the page, only while it is open."""
        top = 6 + HEAD + 8
        for panel in self.panels:
            dots = getattr(panel, "dots", None)
            if dots is None:
                continue
            show = self.expanded and self.stack.currentWidget() is panel
            if show:
                content = self.body.height() - top - PAD
                dots.move(self.body.width() - PAD // 2 - dots.width() // 2 - 1, top + (content - dots.height()) // 2)
                dots.raise_()
            dots.setVisible(show)

    def tab_buttons(self):
        return [self.tab_row.itemAt(j).widget() for j in range(self.tab_row.count())
                if isinstance(self.tab_row.itemAt(j).widget(), QPushButton)]

    def refresh_special(self):
        """Redraw the Apps and Lists pages after a change made elsewhere."""
        for panel in self.panels:
            if hasattr(panel, "draw"):
                panel.draw()
        self.page_heights_changed()

    def page_heights_changed(self):
        if self.expanded:
            self.place()

    def make(self, item, widgets, scs):
        if "w" in item:
            spec = widgets.get(item["w"])
            if spec:
                try:
                    tile = spec["make"](self.app)
                    if (spec["title"], spec["icon"]) != (spec["default_title"], spec["default_icon"]):
                        tile.set_heading(spec["icon"], spec["title"])      # your own name for it
                    return tile
                except Exception:
                    logging.exception("Notch widget %s failed", item["w"])
                    return missing(spec["title"])
            return missing("This widget")
        sc = scs.get(item["s"])
        return ShortcutButton(sc, self.run, self.cfg.get("labels", False)) if sc else missing("This shortcut")

    # -- size and place ---------------------------------------------------
    def target(self):
        scr = QGuiApplication.primaryScreen().geometry()
        top = scr.y() + (FLOAT_GAP if logic.floating(self.cfg) else 0)
        if self.expanded:
            w = self.open_w
            content = self.page_heights[self.page]() if self.page_heights else self.tile_h
            h = 6 + HEAD + 8 + content + PAD
        elif self.pill_hidden():
            w, h, top = max(180, 3 * self.pill_h), HIDDEN_H, scr.y()   # an invisible strip: hover it to open
        else:
            w = max(3 * self.pill_h, self.pill.sizeHint().width() + 2 * self.pill_pad)
            if self.showing_stats:
                w = max(w, round(self.pill_h * 7.2))                  # steady width while the stats change
            w += Grip.WIDTH
            h = self.pill_h
        middle = scr.x() + scr.width() // 2 + self.cfg.get("x_offset", 0)
        x = max(scr.x(), min(scr.right() + 1 - w, middle - w // 2))
        return QRect(x, top, w, h)

    def clamp_offset(self, offset):
        """Keeps the dragged pill on the screen."""
        scr = QGuiApplication.primaryScreen().geometry()
        room = max(0, (scr.width() - self.geometry().width()) // 2)
        return max(-room, min(room, offset))

    def pill_hidden(self):
        """True when you turned the pill off. It still shows a "Timer done" or "Snip saved" message."""
        return not self.cfg.get("show_pill", True) and not self.flash_left

    def place(self, animate=True):
        r = self.target()
        if self.expanded:
            self.body.setGeometry(0, 0, r.width(), r.height())
        else:
            self.pill.setGeometry(0, 0, r.width() - Grip.WIDTH, r.height())
            self.grip.setGeometry(r.width() - Grip.WIDTH - 4, 0, Grip.WIDTH, r.height())
        self.place_dots()
        if animate and self.isVisible():
            self.anim.stop()
            self.anim.setStartValue(self.geometry())
            self.anim.setEndValue(r)
            self.anim.start()
        else:
            self.anim.stop()
            self.setGeometry(r)
            self.settled()

    def settled(self):
        self.pill.setVisible(not self.expanded and not self.pill_hidden())
        self.grip.setVisible(not self.expanded and not self.pill_hidden())
        self.update()

    def show_notch(self):
        self.show()
        try:
            hwnd = ctypes.c_void_p(int(self.winId()))
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
        except Exception:
            logging.exception("Could not set the notch window style")
        self.raise_()

    # -- open and close ---------------------------------------------------
    def expand(self):
        if self.expanded or not self.isVisible():
            return
        self.hover.stop()
        self.expanded, self.away_ms = True, 0
        self.pill.hide()
        self.grip.hide()
        self.body.show()
        self.refresh_tiles(force=True)
        self.head_time.setText(f"{datetime.now():%H:%M}")
        self.anim.setDuration(OPEN_MS)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.fade_in(True)
        self.place()
        self.watch.start()

    def collapse(self):
        if self.typing:
            self.end_typing()
        if not self.expanded:
            return
        self.expanded = False
        self.watch.stop()
        self.body.hide()
        self.fade_anim.stop()
        self.update_pill()
        self.anim.setDuration(CLOSE_MS)
        self.anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.place()

    def fade_in(self, on):
        """The open notch's contents fade in while it grows, so it does not pop in all at once."""
        self.fade_anim.stop()
        self.fade.setEnabled(True)
        self.fade.setOpacity(0.0 if on else 1.0)
        self.fade_anim.setStartValue(0.0)
        self.fade_anim.setEndValue(1.0)
        self.fade_anim.start()

    def go(self, i, animate=True):
        if not self.stack.count():
            return
        self.page = max(0, min(i, self.stack.count() - 1))
        self.stack.setCurrentIndex(self.page)
        for j, b in enumerate(self.tab_buttons()):
            b.setChecked(j == self.page)
        if self.expanded:
            self.refresh_tiles(force=True)
            self.place(animate=animate)
        self.place_dots()

    def preview(self, seconds=2.0):
        """Open for a moment, so a size change can be seen."""
        self.hold_until = time.monotonic() + seconds
        if self.expanded:
            self.place()
        else:
            self.expand()

    def check_leave(self):
        if self.typing:                             # stay open while you type; close if you click another app
            if user32.GetForegroundWindow() != int(self.winId()) and not QApplication.activePopupWidget():
                self.end_typing(give_back=False)
                self.collapse()
            return
        if QApplication.activePopupWidget() or time.monotonic() < getattr(self, "hold_until", 0):
            self.away_ms = 0
            return
        inside = self.geometry().adjusted(-2, 0, 2, 2).contains(QCursor.pos())
        self.away_ms = 0 if inside else self.away_ms + self.watch.interval()
        if self.away_ms >= LEAVE_MS:
            self.collapse()

    def enterEvent(self, e):
        if not self.expanded and self.cfg["open_on"] == "Hover" and not self.grip.underMouse():
            self.hover.start()

    def leaveEvent(self, e):
        if not self.expanded:
            self.hover.stop()
        elif (not self.typing and not QApplication.activePopupWidget() and not self.geometry().contains(QCursor.pos())
              and time.monotonic() >= getattr(self, "hold_until", 0)):
            self.collapse()

    # -- typing -----------------------------------------------------------
    def begin_typing(self, widget):
        """Lets the notch take the keyboard so you can type in it. Your other app gets it back
        when the notch closes (Esc, or moving away when you are done)."""
        if not self.typing:
            self.typing = True
            self.gave_from = user32.GetForegroundWindow()
            hwnd = ctypes.c_void_p(int(self.winId()))
            try:
                if self.windowHandle() is not None:
                    self.windowHandle().setFlag(Qt.WindowDoesNotAcceptFocus, False)
                user32.SetWindowLongW(hwnd, GWL_EXSTYLE, user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & ~WS_EX_NOACTIVATE)
                self.activateWindow()
                user32.SetForegroundWindow(hwnd)
            except Exception:
                logging.exception("Could not let the notch take the keyboard")
        widget.setFocus(Qt.MouseFocusReason)

    def end_typing(self, give_back=True):
        if not self.typing:
            return
        self.typing = False
        for panel in self.panels:
            notes_view = getattr(panel, "notes", None)
            if notes_view is not None and hasattr(notes_view, "flush"):
                notes_view.flush()                 # save what you just typed
        focused = QApplication.focusWidget()
        if focused is not None and self.isAncestorOf(focused):
            focused.clearFocus()
        hwnd = ctypes.c_void_p(int(self.winId()))
        try:
            if self.windowHandle() is not None:
                self.windowHandle().setFlag(Qt.WindowDoesNotAcceptFocus, True)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, user32.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_NOACTIVATE)
            if give_back and self.gave_from and self.gave_from != hwnd.value:
                user32.SetForegroundWindow(ctypes.c_void_p(self.gave_from))
        except Exception:
            logging.exception("Could not give the keyboard back")
        self.gave_from = None

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.expanded:
            self.collapse()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.expanded:
            self.expand()

    def wheelEvent(self, e):
        """Scrolling walks through the tabs. On Lists it stops at the checklist, then at your notes,
        then goes on, as if the two dots were tabs of their own."""
        if not self.expanded or self.stack.count() < 2:
            return
        down = e.angleDelta().y() < 0
        panel = self.stack.currentWidget()
        if hasattr(panel, "step_view") and panel.step_view(down):
            return
        self.go((self.page + (1 if down else -1)) % self.stack.count())
        panel = self.stack.currentWidget()
        if hasattr(panel, "show_view"):
            panel.show_view(0 if down else 1)       # coming from above: checklist first; from below: notes first

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.addAction("Customise the notch…", self.customise)
        menu.addAction("Turn the notch off", self.turn_off)
        menu.exec(e.globalPos())

    # -- every second -----------------------------------------------------
    def tick(self):
        if self.flash_left:
            self.flash_left -= 1
        if self.showing_stats and not self.expanded:
            try:
                self.stat_now = sysstats.latest()
            except Exception:
                logging.exception("Could not read PC stats")
                self.stat_now = {}
            self.stat_left -= 1
            if self.stat_left <= 0:
                self.stat_i, self.stat_left = self.stat_i + 1, STAT_SECONDS
        self.update_pill()
        if self.expanded:
            self.ticks += 1
            self.head_time.setText(f"{datetime.now():%H:%M}")
            self.refresh_tiles()

    def refresh_tiles(self, force=False):
        if not self.page_tiles:
            return
        for t in self.page_tiles[self.page]:
            if force or self.ticks % max(1, t.every) == 0:
                try:
                    t.refresh()
                except Exception:
                    logging.exception("Notch widget refresh failed")

    def study_watch(self):
        page = getattr(self.app, "pages", {}).get("study")
        return page.session.watch if page is not None and hasattr(page, "session") else None

    def running_parts(self, study=True, timer=True, names=False):
        """What is running right now: the study session and the next timer."""
        parts = []
        w = self.study_watch() if study else None
        if w and w.active:
            name = f"{w.subject} " if names else ""
            parts.append(f"<span style='color:{ui.LIME if w.running else ui.MUTED}'>●</span> {name}{timers.clock(w.seconds)}")
        items = timers.active(self.db) if timer else []
        if items:
            more = f" +{len(items) - 1}" if len(items) > 1 else ""
            parts.append(f"{icons.html('@timer', 12, ui.LIME)} {timers.clock(items[0]['end'] - time.time())}{more}")
        return parts

    def pill_html(self):
        if self.flash_left:
            return f"<span style='color:{ui.LIME}'>{self.flash}</span>"
        show = self.cfg["pill"]
        parts = self.running_parts(show["study"], show["timers"], names=True)
        was, self.showing_stats = self.showing_stats, not parts and show.get("stats", True)
        if self.showing_stats and not was:
            sysstats.stats().read()                     # starts the counters, so the next second has numbers
        if self.showing_stats:
            return self.stat_html()
        if show["clock"]:
            parts.append(f"{datetime.now():%H:%M}")
        return "&nbsp;&nbsp;·&nbsp;&nbsp;".join(parts) or "&nbsp;"

    def stat_html(self):
        """One PC stat at a time, changing every few seconds: time and date, CPU, GPU, memory, network."""
        s = self.stat_now
        m = ui.MUTED

        def item(icon, label, value):
            return (f"{icons.html(icon, 12, ui.LIME)}&nbsp;&nbsp;<span style='color:{m}'>{label}</span>"
                    f"&nbsp;&nbsp;{value}")
        cards = [f"{datetime.now():%H:%M}&nbsp;&nbsp;<span style='color:{m}'>{datetime.now():%a %d %b}</span>"]
        if s.get("cpu") is not None:
            cards.append(item("@chip", "CPU", f"{s['cpu']:.0f}%"))
        if s.get("gpu") is not None:
            cards.append(item("@monitor", "GPU", f"{s['gpu']:.0f}%"))
        if s.get("ram") is not None:
            cards.append(item("@archive", "RAM", f"{s['ram']:.0f}%&nbsp;<span style='color:{m}'>"
                                                 f"{s['ram_used']:.1f}/{s['ram_total']:.0f} GB</span>"))
        if s.get("down") is not None:
            cards.append(f"{icons.html('@download', 12, ui.LIME)}&nbsp;{sysstats.speed(s['down'])}&nbsp;&nbsp;"
                         f"{icons.html('@upload', 12, ui.MUTED)}&nbsp;{sysstats.speed(s.get('up'))}")
        return cards[self.stat_i % len(cards)]

    def update_pill(self):
        self.live.setText("&nbsp;&nbsp;·&nbsp;&nbsp;".join(self.running_parts()))
        html = self.pill_html()
        if html != self.pill.text():
            self.pill.setText(html)
            if not self.expanded and self.anim.state() != QAbstractAnimation.Running and self.isVisible():
                self.place(animate=False)

    def timer_done(self, t):
        self.flash, self.flash_left = f"{icons.html('@alarm', 12)} {t['label']} done", 12
        self.update_pill()

    def text_copied(self, text):
        lines = len(text.splitlines())
        self.flash = f"{icons.html('@text', 12)} Text copied" + (f" ({lines} lines)" if lines > 1 else "")
        self.flash_left = 4
        self.update_pill()

    def snip_saved(self, path):
        self.flash, self.flash_left = f"{icons.html('@camera', 12)} Snip saved", 4
        self.update_pill()

    def check_fullscreen(self):
        # While open or showing a menu, leave the window order alone: moving the
        # notch to the top would cover its own drop-down menus.
        if not self.cfg["enabled"] or self.expanded or QApplication.activePopupWidget():
            return
        own = ctypes.c_void_p(int(self.winId()))
        try:
            full = self.cfg["hide_fullscreen"] and fullscreen_app_over(own.value)
        except Exception:
            logging.exception("Full-screen check failed")
            full = False
        if full and self.isVisible() and not self.expanded:
            self.hide()
        elif not full and not self.isVisible():
            self.place(animate=False)
            self.show_notch()
        elif self.isVisible():                      # stay above windows that also want to be on top
            user32.SetWindowPos(own, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)

    # -- actions ----------------------------------------------------------
    def run(self, sc):
        self.collapse()
        # Let the notch shrink first, so it is not in a screenshot and keys reach your app.
        QTimer.singleShot(260 if sc["kind"] in ("keys", "snipsave", "textgrab") else 0, lambda: self._run(sc))

    def _run(self, sc):
        try:
            shortcuts.run(sc, self.app)
        except OSError as e:
            self.app.notify("Shortcut did not work", f"{sc['name']}: {e.strerror or e}")

    def customise(self):
        self.collapse()
        self.app.show_page("notch")
        self.app.bring_up()

    def turn_off(self):
        cfg = logic.config(self.db)
        cfg["enabled"] = False
        logic.save(self.db, cfg)
        self.reload()
        page = getattr(self.app, "pages", {}).get("notch")
        if page is not None and hasattr(page, "refresh"):
            page.refresh()
        self.app.notify("Notch turned off", "Turn it back on in Notch & Shortcuts.")

    def paintEvent(self, _):
        p = QPainter(self)
        if not self.expanded and self.pill_hidden() and self.anim.state() != QAbstractAnimation.Running:
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))      # see-through, but Windows still sends the mouse here
            return
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        if logic.floating(self.cfg):                # an island: rounded on every side
            radius = min(26.0, self.height() / 2) if self.height() > self.pill_h + 4 else self.height() / 2
            path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), radius, radius)
        else:                                       # hangs from the top edge of the screen
            radius = min(20 if self.expanded else round(self.pill_h * 0.47), self.height() / 2)
            path.addRoundedRect(QRectF(0.5, -radius, self.width() - 1, self.height() + radius - 0.5), radius, radius)
        op = getattr(self, "cfg", {}).get("opacity", 87) / 100
        fill = QColor(ui.NOTCH_BG)
        fill.setAlpha(round(255 * op))
        p.fillPath(path, fill)
        edge = QColor(ui.ACCENT)
        edge.setAlpha(round(60 * max(op, 0.4)))
        p.setPen(QPen(edge, 1))
        p.drawPath(path)
