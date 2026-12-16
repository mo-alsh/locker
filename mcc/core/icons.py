"""Thin line icons from the Segoe MDL2 Assets font that comes with Windows.

An icon is stored as "@name" (for example "@copy"). Anything else is shown as
it is, so emoji and letters still work."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel

FONT = "Segoe MDL2 Assets"

GLYPHS = {
    # editing
    "text": "", "copy": "", "paste": "", "cut": "", "undo": "", "redo": "",
    "selectall": "", "save": "", "edit": "", "delete": "", "add": "",
    "crop": "", "camera": "", "photo": "", "print": "", "search": "",
    "zoom": "", "link": "", "attach": "", "share": "", "tag": "",
    # files and system
    "folder": "", "explorer": "", "snip": "", "clipboard": "", "archive": "", "document": "", "page": "", "openfile": "",
    "download": "", "upload": "", "cloud": "", "sync": "", "refresh": "",
    "settings": "", "taskview": "", "desktop": "", "chip": "", "calculator": "", "history": "", "tasks": "", "monitor": "", "apps": "", "window": "",
    "fullscreen": "", "newwindow": "", "lock": "", "unlock": "", "power": "",
    "keyboard": "", "mouse": "", "phone": "", "wifi": "", "bluetooth": "",
    "chart": "", "speed": "", "code": "", "robot": "", "windows": "",
    # media
    "play": "", "pause": "", "stop": "", "close": "", "minus": "",
    "down": "", "left": "", "right": "", "next": "", "previous": "", "music": "",
    "headphones": "", "mic": "", "video": "", "volume": "", "volumeup": "",
    "volumedown": "", "mute": "", "game": "", "brightness": "",
    # time and study
    "clock": "", "timer": "", "alarm": "", "calendar": "",
    "book": "", "library": "", "education": "", "note": "", "flag": "",
    "star": "", "heart": "", "bulb": "", "pin": "", "bolt": "",
    "accept": "", "target": "", "globe": "", "translate": "",
    "moon": "", "health": "", "people": "", "person": "", "home": "",
    "mail": "", "chat": "", "emoji": "", "shop": "", "brush": "",
    "color": "", "quote": "", "fire": "", "broom": "", "info": "",
}

# The groups the symbol picker shows.
GROUPS = {
    "Editing": "snip text clipboard copy paste cut undo redo selectall save edit delete add crop camera photo print search zoom link "
               "attach share tag",
    "Files and system": "folder explorer archive document page openfile download upload cloud sync refresh settings "
                        "taskview desktop monitor apps window fullscreen newwindow lock unlock power keyboard mouse phone "
                        "wifi bluetooth chart chip calculator speed code robot windows history tasks broom",
    "Media": "play pause next previous music headphones mic video volume volumeup volumedown mute game brightness",
    "Time and study": "clock timer alarm calendar book library education note flag star heart bulb pin bolt accept "
                      "target globe translate moon health people person home mail chat emoji shop brush color info",
}


def _name(icon):
    """The line-icon name, also for one saved cut short (an older version kept only 4 letters)."""
    if not isinstance(icon, str) or not icon.startswith("@"):
        return None
    name = icon[1:]
    if name in GLYPHS:
        return name
    matches = [n for n in GLYPHS if n.startswith(name)] if len(name) >= 2 else []
    return matches[0] if len(matches) == 1 else None


def clean(icon, default="@star"):
    """A symbol ready to save: a line-icon name in full, or at most 4 characters of emoji."""
    icon = (icon or "").strip()
    name = _name(icon)
    if name:
        return "@" + name
    return icon[:4] or default


def is_glyph(icon):
    return _name(icon) is not None


def glyph(icon):
    return GLYPHS[_name(icon)]


def font(size):
    f = QFont(FONT)
    f.setPixelSize(size)
    return f


def label(icon, size=20, color=None):
    """A QLabel showing a line icon, or the emoji/text as it is."""
    w = QLabel()
    set_icon(w, icon, size, color)
    w.setAlignment(Qt.AlignCenter)
    return w


def set_icon(w, icon, size=20, color=None):
    c = f"color:{color};" if color else ""
    if is_glyph(icon):
        w.setText(glyph(icon))
        w.setStyleSheet(f"font-family:'{FONT}';font-size:{size}px;{c}background:transparent;")
    else:
        w.setText(icon or "")
        w.setStyleSheet(f"font-size:{round(size * 0.9)}px;{c}background:transparent;")


def pixmap(icon, size=20, color="#f3f1f8"):
    """The icon drawn on a see-through square, for buttons, menus and lists."""
    from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap
    ratio = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1
    pm = QPixmap(round(size * ratio), round(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setPen(QColor(color))
    if is_glyph(icon):
        p.setFont(font(round(size * 0.9)))
        p.drawText(_rect(size), Qt.AlignCenter, glyph(icon))
    else:
        f = QFont("Segoe UI Emoji")
        f.setPixelSize(round(size * 0.8))
        p.setFont(f)
        p.drawText(_rect(size), Qt.AlignCenter, icon or "")
    p.end()
    return pm


def _rect(size):
    from PySide6.QtCore import QRect
    return QRect(0, 0, size, size)


def qicon(icon, size=20, color="#f3f1f8"):
    from PySide6.QtGui import QIcon
    return QIcon(pixmap(icon, size, color))


def html(icon, size=14, color=None):
    """Inline rich text for a label that mixes an icon with words."""
    c = f"color:{color};" if color else ""
    if is_glyph(icon):
        return f"<span style=\"font-family:'{FONT}';font-size:{size}px;{c}\">{glyph(icon)}</span>"
    return f"<span style='{c}'>{icon}</span>"
