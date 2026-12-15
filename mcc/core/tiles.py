"""Small widgets that live in the notch. Every module can offer some."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import icons, ui


ALPHA = [1.0]                                    # how solid notch tiles are; the notch sets it


def paint_panel(w, fill, edge, radius=18):
    """Draws a rounded tile background at the notch's see-through level. Painted by hand
    because Qt stylesheets do not reliably keep see-through colours on these tiles."""
    p = QPainter(w)
    p.setRenderHint(QPainter.Antialiasing)
    a = ALPHA[0]
    f, e = QColor(fill), QColor(edge)
    f.setAlphaF(a)
    e.setAlphaF(a)
    p.setPen(QPen(e, 1))
    p.setBrush(f)
    p.drawRoundedRect(QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    p.end()


def text(t="", size=13, color=None, bold=False, wrap=False):
    w = QLabel(t)
    w.setStyleSheet(f"font-size:{size}px;" + (f"color:{color};" if color else "") + ("font-weight:600;" if bold else ""))
    w.setWordWrap(wrap)
    return w


def btn(t, fn):
    """A small text button."""
    b = QPushButton(t)
    b.setObjectName("tbtn")
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    b.clicked.connect(lambda *_: fn())
    return b


def ibtn(icon, fn, tip="", main=False, size=30):
    """A round icon button. The main one is lime, like a play button."""
    b = QPushButton()
    b.setObjectName("tmain" if main else "ticon")
    b.setFixedSize(size, size)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    b.setToolTip(tip)
    set_ibtn(b, icon, tip)
    b.clicked.connect(lambda *_: fn())
    return b


def set_ibtn(b, icon, tip=None):
    b.setText(icons.glyph(icon) if icons.is_glyph(icon) else icon)
    b.setFont(icons.font(13) if icons.is_glyph(icon) else QFont("Segoe UI", 10))
    if tip is not None:
        b.setToolTip(tip)


def hrow(*items, spacing=6):
    w = QWidget()
    l = QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(spacing)
    for i in items:
        l.addStretch() if i is None else l.addWidget(i)
    if None not in items:
        l.addStretch()
    return w


def hm(minutes):
    h, m = divmod(round(minutes), 60)
    return f"{h}h {m}m" if h else f"{m}m"


class Ring(QWidget):
    """A thin progress ring with text in the middle."""

    def __init__(self, size=58, color=ui.LIME):
        super().__init__()
        self.setFixedSize(size, size)
        self.value, self.label, self.color = 1.0, "", color

    def set(self, value, label, color=None):
        self.value, self.label = max(0.0, min(1.0, value)), label
        if color:
            self.color = color
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(3, 3, self.width() - 6, self.height() - 6)
        p.setPen(QPen(QColor(ui.RING_BG), 4))
        p.drawEllipse(r)
        if self.value > 0:
            pen = QPen(QColor(self.color), 4)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(r, 90 * 16, -round(self.value * 360 * 16))
        f = QFont("Segoe UI", 1, QFont.DemiBold)
        f.setPixelSize(max(11, round(self.width() * 0.22)))
        p.setFont(f)
        p.setPen(QColor(ui.TEXT))
        p.drawText(self.rect(), Qt.AlignCenter, self.label)


class Tile(QFrame):
    """A notch widget. Put widgets in self.lay in build(); refresh() runs
    every `every` seconds while the notch is open. Clicking the tile's
    background opens the page named in `opens`."""

    every = 1
    opens = None
    heading = ""
    icon = ""

    def __init__(self, app):
        super().__init__()
        self.app, self.db = app, app.db
        self.setObjectName("tile")
        self.hovered = False
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(14, 10, 14, 10)
        self.lay.setSpacing(4)
        self.top = QHBoxLayout()
        self.top.setSpacing(6)
        self.head_icon = icons.label(self.icon, 13, ui.MUTED)
        self.head = text(self.heading, 12, ui.MUTED)
        self.top.addWidget(self.head_icon)
        self.top.addWidget(self.head)
        self.top.addStretch()
        self.lay.addLayout(self.top)
        if not self.icon:
            self.head_icon.hide()
        if self.opens:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Click to open in Locker")
        self.build()
        self.lay.addStretch()
        self.refresh()

    def set_heading(self, icon, heading):
        """Your own name and symbol for this tile."""
        self.heading = heading
        self.head.setText(heading)
        icons.set_icon(self.head_icon, icon, 13, ui.MUTED)
        self.head_icon.setVisible(bool(icon))

    def build(self):
        pass

    def refresh(self):
        pass

    def page(self, page_id):
        return getattr(self.app, "pages", {}).get(page_id)

    def paintEvent(self, e):
        paint_panel(self, ui.TILE, ui.TILE_EDGE if self.hovered else ui.TILE_LINE)

    def enterEvent(self, e):
        self.hovered = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hovered = False
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.opens and e.button() == Qt.LeftButton:
            self.app.show_page(self.opens)
            self.app.bring_up()
