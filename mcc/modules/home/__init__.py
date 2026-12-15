import random
import time

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QGridLayout, QWidget

from ...core import icons, profile, ui
from . import logic


class Arena(QWidget):
    """Two break games on one canvas: reaction time and target rush."""
    TARGETS = 15

    def __init__(self, page):
        super().__init__()
        self.page, self.db = page, page.db
        self.setMinimumHeight(260)
        self.state, self.text = "idle", "Pick a game below"
        self.t0, self.hits, self.target = 0.0, 0, QPointF()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.go)

    def reaction(self):
        self.state, self.text = "wait", "Wait for green…"
        self.timer.start(random.randint(1200, 3500))
        self.update()

    def go(self):
        self.state, self.text = "go", "CLICK!"
        self.repaint()                       # draw now, so timing is fair
        self.t0 = time.perf_counter()

    def rush(self):
        self.timer.stop()
        self.state, self.hits, self.t0 = "rush", 0, time.perf_counter()
        self.place()

    def place(self):
        self.target = QPointF(random.randint(40, max(41, self.width() - 40)), random.randint(40, max(41, self.height() - 40)))
        self.update()

    def finish(self, game, score, text):
        old = logic.best(self.db, game)
        logic.save_score(self.db, game, score)
        self.state = "idle"
        self.text = text + ("\nNew best!" if old is None or score < old else f"\nBest: {old:.0f} ms" if game == "reaction" else f"\nBest: {old:.2f} s")
        self.page.refresh()
        self.update()

    def mousePressEvent(self, e):
        now = time.perf_counter()
        if self.state == "wait":
            self.timer.stop()
            self.state, self.text = "idle", "Too early! Try again."
        elif self.state == "go":
            ms = (now - self.t0) * 1000
            return self.finish("reaction", ms, f"{ms:.0f} ms")
        elif self.state == "rush":
            d = e.position() - self.target
            if d.x() ** 2 + d.y() ** 2 <= 30 ** 2:
                self.hits += 1
                if self.hits >= self.TARGETS:
                    return self.finish("rush", now - self.t0, f"{now - self.t0:.2f} s for {self.TARGETS} targets")
                self.place()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor({"wait": "#5a2630", "go": "#1f7a55"}.get(self.state, ui.BG)))
        p.drawRoundedRect(self.rect(), 14, 14)
        p.setPen(QColor(ui.TEXT))
        if self.state == "rush":
            p.setFont(QFont("Segoe UI", 12))
            p.drawText(16, 28, f"{self.hits} / {self.TARGETS}")
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ui.WARN))
            p.drawEllipse(self.target, 26, 26)
            p.setBrush(QColor(ui.BG))
            p.drawEllipse(self.target, 10, 10)
        else:
            p.setFont(QFont("Segoe UI", 22, QFont.Bold))
            p.drawText(self.rect(), Qt.AlignCenter, self.text)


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
        self.scores = ui.muted()
        self.body.addWidget(ui.card(
            self.arena, ui.row(ui.button("Reaction test", self.arena.reaction, "big"),
                               ui.button("Target rush", self.arena.rush, "big")), self.scores, heading="Break time"))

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
        r, t = logic.best(self.db, "reaction"), logic.best(self.db, "rush")
        self.scores.setText(f"Best reaction: {f'{r:.0f} ms' if r else 'none yet'}    Best target rush: {f'{t:.2f} s' if t else 'none yet'}")


from .tiles import WIDGETS  # noqa: E402

MODULE = {"id": "home", "title": "Home", "icon": "@home", "order": 0, "page": HomePage, "widgets": WIDGETS}
