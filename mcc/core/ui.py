"""Dark theme and the small set of widgets every module uses."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

# A deep violet-black theme: violet for actions, lime for "running" and "done".
BG, PANEL, PANEL2, LINE = "#0e0c14", "#16131e", "#211d2c", "#2d2840"
TEXT, MUTED = "#f3f1f8", "#9d96b0"
ACCENT, GOOD, WARN, BAD = "#8b5cf6", "#b5e550", "#f5a524", "#f43f5e"
LIME, CYAN, NOTCH_BG = "#d4f34a", "#22d3ee", "#09080d"
DEFAULT_ACCENT = ACCENT
# Shades used by the notch and its tiles. Every dark colour lives in a named value like these,
# so set_base() can re-tint the whole app.
TILE, TILE_LINE, TILE_HOVER, TILE_EDGE = "#17151d", "#24212d", "#201d29", "#312c3e"
LINE2, CHIP_HOVER, TAB_ON, RING_BG, BG_DEEP = "#3a3449", "#2f2a3b", "#1d1a25", "#2a2635", "#0b0a10"
FAINT, FAINT2, TAB_TEXT, DISABLED = "#6f6882", "#5d5670", "#8a83a0", "#6b7183"
DEFAULT_BASE = BG
BASES = [("Violet night", "#7c5cd6", DEFAULT_BASE), ("Midnight blue", "#3b6fd6", "#3b6fd6"), ("Ocean", "#1f9bb0", "#1f9bb0"),
         ("Forest", "#2f9e5b", "#2f9e5b"), ("Graphite", "#808080", "#808080"), ("Wine", "#b03a5b", "#b03a5b"),
         ("Mocha", "#a87a4f", "#a87a4f")]                 # (name, swatch colour, value saved)
SWATCHES = [("Violet", "#8b5cf6"), ("Blue", "#3b82f6"), ("Cyan", "#06b6d4"), ("Green", "#22c55e"),
            ("Lime", "#a3e635"), ("Orange", "#f97316"), ("Red", "#ef4444"), ("Pink", "#ec4899")]


def mix(color, base, amount):
    """`color` blended into `base`: amount 0 is all base, 1 is all color."""
    a, b = QColor(color), QColor(base)
    return QColor(*(round(x * amount + y * (1 - amount)) for x, y in
                    ((a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue())))).name()


def rgba(color, alpha):
    """A css colour with see-through: alpha 0 to 1."""
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {max(0, min(255, round(alpha * 255)))})"


def tints(accent):
    """The accent and the darker shades made from it: selected rows, soft hover, the window glow."""
    return {"ACCENT": accent, "SEL": mix(accent, BG, 0.22), "SEL2": mix(accent, BG, 0.12), "GLOW": mix(accent, BG, 0.14)}


def readable(color):
    """The colour, lightened if it is too dark to see on the dark theme."""
    c = QColor(color)
    if not c.isValid():
        return DEFAULT_ACCENT
    h, s, l, _ = c.getHslF()
    if l < 0.42:
        c.setHslF(max(h, 0), s, 0.5)
    return c.name()


SEL, SEL2, GLOW = (tints(ACCENT)[k] for k in ("SEL", "SEL2", "GLOW"))

def style():
    return f"""
* {{ font-family: 'Segoe UI'; font-size: 15px; color: {TEXT}; }}
QMainWindow {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {GLOW}, stop:0.55 {BG}, stop:1 {BG_DEEP}); }}
QDialog, QMessageBox {{ background: {BG}; }}
#page {{ background: transparent; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QLabel {{ background: transparent; }}
#nav {{ background: {rgba(PANEL, 0.85)}; border-right: 1px solid {LINE}; }}
#nav QPushButton {{ text-align: left; padding: 12px 16px; border: none; border-radius: 12px;
    background: transparent; font-size: 15px; color: {MUTED}; }}
#nav QPushButton:hover {{ background: {PANEL2}; color: {TEXT}; }}
#nav QPushButton:checked {{ background: {SEL}; color: {TEXT}; font-weight: 600; }}
#card {{ background: {rgba(PANEL, 0.9)}; border: 1px solid {LINE}; border-radius: 18px; }}
QPushButton {{ background: {PANEL2}; border: 1px solid {LINE}; border-radius: 12px;
    padding: 9px 16px; min-height: 22px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:focus {{ border: 1px solid {ACCENT}; }}
QPushButton[kind="ghost"] {{ background: transparent; border: 1px solid transparent; color: {MUTED}; padding: 7px 12px; }}
QPushButton[kind="ghost"]:hover {{ background: {PANEL2}; color: {TEXT}; }}
QMenu {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {PANEL2}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 6px; }}
QSlider::groove:horizontal {{ height: 4px; background: {PANEL2}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
QPushButton:disabled {{ color: {DISABLED}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton[kind="danger"] {{ background: #4a2530; border-color: {BAD}; }}
QPushButton[kind="big"] {{ background: {ACCENT}; border: none; color: white; font-size: 20px;
    font-weight: 700; padding: 20px 30px; border-radius: 14px; }}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit {{
    background: {BG}; border: 1px solid {LINE}; border-radius: 8px; padding: 8px; min-height: 22px;
    selection-background-color: {ACCENT}; }}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {PANEL2}; selection-background-color: {ACCENT}; }}
QTableWidget, QListWidget, QTreeWidget {{ background: {BG}; border: 1px solid {LINE}; border-radius: 8px;
    gridline-color: {LINE}; alternate-background-color: {PANEL}; }}
QTableWidget::item, QListWidget::item, QTreeWidget::item {{ padding: 6px; }}
QListWidget::item:selected, QTableWidget::item:selected, QTreeWidget::item:selected {{ background: {PANEL2}; color: {TEXT}; }}
QHeaderView::section {{ background: {PANEL2}; border: none; padding: 8px; color: {MUTED}; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 12px 20px; border-bottom: 3px solid transparent; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 3px solid {ACCENT}; font-weight: 600; }}
QProgressBar {{ background: {PANEL2}; border: none; border-radius: 6px; max-height: 12px; min-height: 12px; }}
QProgressBar::chunk {{ background: {GOOD}; border-radius: 6px; }}
QCheckBox {{ spacing: 10px; background: transparent; }}
QCheckBox::indicator {{ width: 22px; height: 22px; border: 2px solid {MUTED}; border-radius: 6px; background: {BG}; }}
QRadioButton {{ spacing: 10px; background: transparent; }}
QRadioButton::indicator {{ width: 18px; height: 18px; border: 2px solid {MUTED}; border-radius: 11px; background: {BG}; }}
QRadioButton::indicator:checked {{ background: {ACCENT}; border-color: {TEXT}; }}
QListWidget::indicator, QTreeWidget::indicator {{ width: 18px; height: 18px; border: 2px solid {MUTED}; border-radius: 5px; background: {BG}; }}
QListWidget::indicator:checked, QTreeWidget::indicator:checked {{ background: {GOOD}; border-color: {GOOD}; }}
QSpinBox, QDoubleSpinBox {{ font-size: 17px; }}
QCheckBox::indicator:checked {{ background: {GOOD}; border-color: {GOOD}; }}
QToolTip {{ background: {PANEL2}; color: {TEXT}; border: 1px solid {LINE}; padding: 6px; }}
QScrollBar:vertical {{ background: transparent; width: 12px; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 6px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""


STYLE = style()


def set_accent(color, app=None):
    """Makes `color` the main colour everywhere: the app's styles, every open window,
    and the styles that modules made when they loaded. Returns the colour used."""
    global ACCENT, SEL, SEL2, GLOW, STYLE
    new = tints(readable(color))
    old = tints(ACCENT)
    ACCENT, SEL, SEL2, GLOW = new["ACCENT"], new["SEL"], new["SEL2"], new["GLOW"]
    _retint(old, app)
    STYLE = style()
    if app is not None:
        apply(app)
    return ACCENT


def _everywhere(change, app, own=False):
    """Runs `change` over every style string: modules' named styles and colours, and open windows."""
    import sys
    for name, mod in list(sys.modules.items()):
        if name.startswith("mcc.") and mod is not None and (own or name != __name__):
            for k, v in list(vars(mod).items()):
                if isinstance(v, str) and k.isupper() and ("#" in v or "rgba(" in v):
                    if mod is sys.modules[__name__] and k in _KEEP:
                        continue
                    nv = change(v)
                    if nv != v:
                        setattr(mod, k, nv)
    if app is not None:
        for w in app.allWidgets():
            s = w.styleSheet()
            if s:
                ns = change(s)
                if ns != s:
                    w.setStyleSheet(ns)


def _retint(old, app):
    """After the accent or the background changed: swap the old accent shades for the new ones."""
    global SEL, SEL2, GLOW
    new = tints(ACCENT)
    SEL, SEL2, GLOW = new["SEL"], new["SEL2"], new["GLOW"]
    pairs = [(old[k], new[k]) for k in old if old[k] != new[k]]
    if not pairs:
        return

    def swap(s):
        for a, b in pairs:
            s = s.replace(a, b)
        return s
    _everywhere(swap, app)


# -- background colour -------------------------------------------------------
_KEEP = {"ACCENT", "SEL", "SEL2", "GLOW", "STYLE", "DEFAULT_ACCENT", "DEFAULT_BASE", "GOOD", "WARN", "BAD", "LIME", "CYAN",
         "TEXT", "BASE"}
BASE = DEFAULT_BASE                                 # the colour you picked for the background
_ORIGINAL = {}                                      # tinted colour -> the colour it started as


def _base_params(color):
    """(hue, how colourful) for a picked background colour. Grey gives a neutral, almost black theme."""
    c = QColor(color)
    h, s = c.hslHueF(), c.hslSaturationF()
    if color.lower() == DEFAULT_BASE:
        return _hue_default(), 1.0
    if h < 0 or s < 0.08:
        return _hue_default(), 0.12
    return h, min(1.8, 0.5 + s)


def _hue_default():
    return QColor(DEFAULT_BASE).hslHueF()


def _is_surface(c, hue, family):
    """True for the theme's own dark and grey shades, not for red, lime or the accent."""
    if c.name() in family:
        return False
    h, s, l = c.hslHueF(), c.hslSaturationF(), c.lightnessF()
    if l >= 0.75:
        return False
    if h < 0 or s < 0.06:
        return True
    dist = min(abs(h - hue), 1 - abs(h - hue))
    return dist <= 0.14 and s <= 0.45


def _tone(c, hue, strength):
    l = c.lightnessF()
    s = (0.25 if l < 0.4 else 0.14) * strength
    out = QColor.fromHslF(hue, max(0.0, min(1.0, s)), l)
    out.setAlpha(c.alpha())
    return out


def set_base(color, app=None):
    """Tints every background, panel, tile and line with `color`, keeping how light or dark each one is,
    so text stays easy to read. Returns the colour used."""
    import re
    global BASE, STYLE
    color = QColor(color).name() if QColor(color).isValid() else DEFAULT_BASE
    default = color == DEFAULT_BASE
    hue, strength = _base_params(color)
    old_tints = tints(ACCENT)
    family = {v.lower() for v in old_tints.values()}
    start_hue = _hue_default()

    def recolour(name):
        """Always worked out from the colour it started as, so going back is exact."""
        orig = _ORIGINAL.get(name, name)
        c = QColor(orig)
        if default or not _is_surface(c, start_hue, family):
            return orig if orig != name or default else name
        out = _tone(c, hue, strength).name()
        _ORIGINAL[out] = orig
        return out

    def hex_sub(m):
        return recolour(m.group(0).lower())

    def rgba_sub(m):
        t = QColor(recolour(QColor(int(m.group(1)), int(m.group(2)), int(m.group(3))).name()))
        return f"rgba({t.red()}, {t.green()}, {t.blue()}, {m.group(4)})"

    def change(s):
        s = re.sub(r"#[0-9a-fA-F]{6}\b", hex_sub, s)
        return re.sub(r"rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\s*\)", rgba_sub, s)

    _everywhere(change, app, own=True)
    BASE = color
    _retint(old_tints, app)                          # the accent's shades mix with the new background
    STYLE = style()
    if app is not None:
        apply(app)
    return color


def apply(app):
    """Dark palette for native parts, then the stylesheet."""
    app.setStyle("Fusion")
    p = QPalette()
    for role, c in ((QPalette.Window, BG), (QPalette.Base, BG), (QPalette.AlternateBase, PANEL), (QPalette.Button, PANEL2),
                    (QPalette.Text, TEXT), (QPalette.WindowText, TEXT), (QPalette.ButtonText, TEXT), (QPalette.Highlight, ACCENT),
                    (QPalette.HighlightedText, "#ffffff"), (QPalette.PlaceholderText, MUTED), (QPalette.ToolTipBase, PANEL2), (QPalette.ToolTipText, TEXT)):
        p.setColor(role, QColor(c))
    app.setPalette(p)
    app.setStyleSheet(style())


def label(text="", size=15, color=None, bold=False, wrap=True):
    w = QLabel(text)
    w.setStyleSheet(f"font-size:{size}px;" + (f"color:{color};" if color else "") + ("font-weight:700;" if bold else ""))
    w.setWordWrap(wrap)
    return w


def title(text):
    return label(text, 28, bold=True)


def muted(text=""):
    return label(text, 14, MUTED)


def arabic(text="", size=40, color=None):
    """Right-to-left label in a font with clear harakat."""
    w = QLabel(text)
    w.setLayoutDirection(Qt.RightToLeft)
    w.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
    w.setWordWrap(True)
    w.setStyleSheet(f"font-family:'Traditional Arabic','Segoe UI';font-size:{size}px;" + (f"color:{color};" if color else ""))
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return w


def button(text, on_click=None, kind=""):
    b = QPushButton(text)
    b.setProperty("kind", kind)
    b.setCursor(Qt.PointingHandCursor)
    if on_click:
        b.clicked.connect(lambda *_: on_click())
    return b


def row(*items, stretch=True):
    w = QWidget()
    l = QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(10)
    for i in items:
        l.addStretch() if i is None else l.addWidget(i)
    if stretch and None not in items:
        l.addStretch()
    return w


def card(*items, heading=None):
    f = QFrame()
    f.setObjectName("card")
    l = QVBoxLayout(f)
    l.setContentsMargins(20, 18, 20, 18)
    l.setSpacing(12)
    if heading:
        l.addWidget(label(heading, 18, bold=True))
    for i in items:
        l.addWidget(i)
    return f


def bar(value=0, maximum=100):
    b = QProgressBar()
    b.setTextVisible(False)
    b.setMaximum(max(1, maximum))
    b.setValue(value)
    return b


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w:
            w.hide()
            w.deleteLater()


def confirm(parent, heading, text, yes="Yes", detail=None):
    """A yes/no question whose safe answer is the default."""
    box = QMessageBox(parent)
    box.setWindowTitle(heading)
    box.setText(text)
    if detail:
        box.setDetailedText(detail)
    ok = box.addButton(yes, QMessageBox.AcceptRole)
    cancel = box.addButton("Cancel", QMessageBox.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton() is ok


def tell(parent, heading, text):
    QMessageBox.information(parent, heading, text)


class Page(QWidget):
    """Base class for a module page: a scrolling column. Add to `self.body`."""

    heading = ""

    def __init__(self, app):
        super().__init__()
        self.app, self.db = app, app.db
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        inner = QWidget()
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(28, 24, 28, 24)
        self.body.setSpacing(16)
        scroll.setWidget(inner)
        if self.heading:
            self.body.addWidget(title(self.heading))
        self.build()
        self.body.addStretch()

    def build(self):
        raise NotImplementedError

    def refresh(self):
        """Called every time the page is shown."""


class BarChart(QWidget):
    """Single-series bars: one hue, value labels, light baseline, hover tooltip."""

    def __init__(self):
        super().__init__()
        self.points, self.unit = [], ""
        self.setMinimumHeight(240)
        self.setMouseTracking(True)

    def set_data(self, points, unit=""):
        self.points, self.unit = points, unit
        self.update()

    def _slot(self):
        return (self.width() - 20) / max(1, len(self.points))

    def mouseMoveEvent(self, e):
        i = int((e.position().x() - 10) // self._slot())
        if 0 <= i < len(self.points):
            name, v = self.points[i]
            self.setToolTip(f"Week of {name}: {v:,.10g} {self.unit}")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        top, base = 30, self.height() - 34
        p.setPen(QPen(QColor(LINE), 1))
        p.drawLine(10, base, self.width() - 10, base)
        p.setFont(QFont("Segoe UI", 10))
        peak = max([v for _, v in self.points] + [0])
        if not peak:
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, "Nothing logged yet. Your first set will show here.")
            return
        slot = self._slot()
        for i, (name, v) in enumerate(self.points):
            h = (base - top) * v / peak
            w = min(48, slot * 0.6)
            x = 10 + slot * i + (slot - w) / 2
            if v:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(ACCENT))
                p.drawRoundedRect(QRectF(x, base - h, w, h), 4, 4)
                p.setPen(QColor(TEXT))
                p.drawText(QRectF(x - 30, base - h - 22, w + 60, 20), Qt.AlignCenter, f"{v:,.10g}")
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(10 + slot * i, base + 6, slot, 22), Qt.AlignCenter, name)
