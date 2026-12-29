from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QScrollArea, QWidget

from ...core import icons, profile, ui
from . import logic
from .games import Arena


class HomePage(ui.Page):
    def build(self):
        self.hello = ui.title("")
        self.body.addWidget(self.hello)
        logic.setup(self.db)
        self.quote = ui.label("", 20)
        self.body.addWidget(ui.card(self.quote, heading="Quote of the day"))

        holder = QWidget()
        g = QGridLayout(holder)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(16)
        self.nums = {}
        for i, (key, icon, name) in enumerate((("study", "@book", "Study streak"), ("week", "@clock", "Studied this week"))):
            n, sub = ui.label("0", 44, bold=True), ui.muted()
            self.nums[key] = (n, sub)
            color = (ui.LIME, ui.ACCENT)[i]
            c = ui.card(ui.label(f"{icons.html(icon, 16, color)}&nbsp;&nbsp;{name}", 15, ui.MUTED), n, sub,
                        ui.row(ui.button("Open", lambda: self.app.show_page("study"))))
            g.addWidget(c, 0, i)
            g.setColumnStretch(i, 1)
        self.body.addWidget(holder)

        self.badge_holder = QWidget()
        self.badges = QGridLayout(self.badge_holder)
        self.badges.setContentsMargins(0, 0, 0, 0)
        self.badge_title = ui.label("", 18, bold=True)
        self.body.addWidget(ui.card(self.badge_title, self.badge_holder))

        self.arena = Arena(self)
        picks = QWidget()
        g = QGridLayout(picks)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(6)
        self.scores = {}
        for i, (game, name, how) in enumerate(logic.GAMES):
            b = ui.button(name, partial(self.play, game), "primary")
            b.setToolTip(how)
            self.scores[game] = ui.muted()
            self.scores[game].setAlignment(Qt.AlignHCenter | Qt.AlignTop)
            self.scores[game].setContentsMargins(0, 0, 0, 8)
            g.addWidget(b, i // 3 * 2, i % 3)
            g.addWidget(self.scores[game], i // 3 * 2 + 1, i % 3)
            g.setColumnStretch(i % 3, 1)
        self.body.addWidget(ui.card(self.arena, picks, heading="Break time"))

    def play(self, game):
        """Starts a game, with the whole canvas in view."""
        self.findChild(QScrollArea).ensureWidgetVisible(self.arena, 0, 12)
        getattr(self.arena, game)()

    def refresh(self):
        name = profile.name(self.db)
        self.hello.setText(f"{profile.greeting(self.db)}, {name} 👋" if name else f"{profile.greeting(self.db)} 👋")
        self.quote.setText("\u200e" + logic.quote())
        v = logic.streaks(self.db)["study"]
        n, sub = self.nums["study"]
        n.setText(str(v))
        sub.setText("day" + ("" if v == 1 else "s") + (" in a row" if v else ". Start today!"))
        from ..study import logic as study
        week = study.totals(self.db)[1]
        n, sub = self.nums["week"]
        n.setText(f"{int(week // 60)}h {int(week % 60)}m")
        sub.setText("Since Monday")
        new = logic.update_badges(self.db)
        if new:
            self.app.notify("Badge unlocked", ", ".join(new))
        have = logic.earned(self.db)
        items = logic.badge_list(self.db)
        self.badge_title.setText(f"Badges: {len(have)} of {len(items)}")
        ui.clear(self.badges)
        for i, (bid, icon, name, how, n, goal) in enumerate(items):
            got = bid in have
            text = (f"{icons.html('@accept' if got else '@lock', 13, ui.LIME if got else ui.MUTED)}&nbsp;&nbsp;{name}<br>"
                    f"<span style='color:{ui.MUTED}'>{how}</span>" + ("" if got or goal == 1 else f"&nbsp;&nbsp;({n:.0f}/{goal})"))
            w = ui.label(text, 14, ui.TEXT if got else ui.MUTED)
            w.setContentsMargins(6, 8, 6, 8)
            self.badges.addWidget(w, i // 4, i % 4)
        for game, line in self.scores.items():
            score = logic.best(self.db, game)
            line.setText(f"{'Record' if game in logic.RECORDS else 'Best'}: {logic.score_text(game, score)}" if score else "Not played yet")


from .tiles import WIDGETS  # noqa: E402

MODULE = {"id": "home", "title": "Home", "icon": "@home", "order": 0, "page": HomePage, "widgets": WIDGETS}
