"""Picking a symbol for a tile: line icons first, then emoji."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog, QGridLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QVBoxLayout, QWidget,
    QWidgetAction,
)

from ...core import icons, ui

EMOJI = {
    "Emoji": "⭐ 🔥 ✅ ❤️ 💡 📌 🚀 ⚡ 🎯 🏆 💎 🔔 🎉 👍 📚 📝 🎓 🧠 🧪 🌍 💻 🎮 🎧 🎵 📷 🌐 💬 📧 🛒 💪 🏃 🥗 🌙 🕌 📿 ✨",
}
GROUPS = {**{k: " ".join("@" + n for n in v.split()) for k, v in icons.GROUPS.items()}, **EMOJI}


class SymbolPicker(QMenu):
    """Opens under a button; click a symbol to choose it."""
    picked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(12, 10, 12, 12)
        v.setSpacing(4)
        for name, symbols in GROUPS.items():
            head = QLabel(name.upper())
            head.setStyleSheet(f"color:{ui.FAINT};font-size:11px;font-weight:600;padding-top:6px;")
            v.addWidget(head)
            grid = QGridLayout()
            grid.setSpacing(2)
            for i, s in enumerate(symbols.split()):
                b = QPushButton("" if icons.is_glyph(s) else s)
                if icons.is_glyph(s):
                    b.setObjectName("glyph")
                    b.setIcon(icons.qicon(s, 20))
                    b.setIconSize(QSize(20, 20))
                    b.setToolTip(s[1:])
                else:
                    b.setObjectName("symbol")
                b.setFixedSize(38, 34)
                b.setCursor(Qt.PointingHandCursor)
                b.setFocusPolicy(Qt.NoFocus)
                b.clicked.connect(lambda _=0, s=s: (self.picked.emit(s), self.close()))
                grid.addWidget(b, i // 10, i % 10)
            v.addLayout(grid)
        scroll = QScrollArea()
        scroll.setWidget(body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFixedSize(body.sizeHint().width() + 18, 380)
        scroll.setStyleSheet(f"""
            QPushButton#symbol, QPushButton#glyph {{ padding: 0; min-height: 0; border-radius: 8px; color: {ui.TEXT};
                background: transparent; border: 1px solid transparent; font-family: 'Segoe UI Emoji'; font-size: 17px; }}
            QPushButton#glyph {{ font-family: '{icons.FONT}'; font-size: 17px; }}
            QPushButton#symbol:hover, QPushButton#glyph:hover {{ background: {ui.PANEL2}; border-color: {ui.LINE}; }}""")
        act = QWidgetAction(self)
        act.setDefaultWidget(scroll)
        self.addAction(act)


class IconButton(QPushButton):
    """A square button showing the chosen symbol. Click it to pick another."""
    changed = Signal(str)

    def __init__(self, value="@star", parent=None):
        super().__init__(parent)
        self.setFixedSize(46, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Pick a symbol")
        self.setIconSize(QSize(22, 22))
        self.picker = SymbolPicker(self)
        self.picker.picked.connect(self.set_value)
        self.clicked.connect(lambda: self.picker.exec(self.mapToGlobal(self.rect().bottomLeft())))
        self._value = ""
        self.set_value(value)

    def value(self):
        return self._value

    def set_value(self, value):
        self._value = value or "@star"
        self.setIcon(icons.qicon(self._value, 22))
        self.changed.emit(self._value)


class RenameDialog(QDialog):
    """Change the name and symbol of a tile, or put them back."""

    def __init__(self, parent, name, icon, default_name, default_icon):
        super().__init__(parent)
        self.setWindowTitle("Rename")
        self.defaults = (default_name, default_icon)
        self.icon = IconButton(icon)
        self.name = QLineEdit(name)
        self.name.setMaxLength(30)
        self.name.setMinimumWidth(280)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        v.setSpacing(12)
        v.addWidget(ui.label("Rename and change symbol", 18, bold=True))
        v.addWidget(ui.row(self.icon, self.name))
        v.addWidget(ui.muted(f"Default name: {default_name}"))
        v.addWidget(ui.row(ui.button("Reset to default", self.reset, "ghost"), None,
                           ui.button("Cancel", self.reject), ui.button("Save", self.accept, "primary")))
        self.name.setFocus()
        self.name.selectAll()

    def reset(self):
        self.name.setText(self.defaults[0])
        self.icon.set_value(self.defaults[1])

    def values(self):
        return self.name.text(), self.icon.value()
