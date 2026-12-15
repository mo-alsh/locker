"""Home widgets for the notch."""
from ...core import icons, ui
from ...core.tiles import Tile, text
from . import logic


class StreaksTile(Tile):
    heading = "Streaks"
    icon = "@bolt"
    opens = "home"
    every = 60

    def build(self):
        logic.setup(self.db)
        self.big = text("", 20, bold=True)
        self.small = text("study days in a row", 11, ui.MUTED)
        self.lay.addWidget(self.big)
        self.lay.addWidget(self.small)

    def refresh(self):
        s = logic.streaks(self.db)
        part = lambda icon, n, c: f"{icons.html(icon, 16, c)} {n}"
        self.big.setText(part("@book", s["study"], ui.LIME))


class QuoteTile(Tile):
    heading = "Quote of the day"
    icon = "@chat"
    every = 600

    def build(self):
        self.quote = text("", 13, wrap=True)
        self.lay.addWidget(self.quote)

    def refresh(self):
        self.quote.setText("‎" + logic.quote())


WIDGETS = [
    {"id": "home.streaks", "title": "Streaks", "icon": "@bolt", "make": StreaksTile},
    {"id": "home.quote", "title": "Quote of the day", "icon": "@chat", "make": QuoteTile},
]
