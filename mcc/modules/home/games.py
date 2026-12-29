"""The break games on the Home page. They share one canvas, a live timer and a list of best scores."""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from ...core import ui
from . import arcade, logic

HEAD = 44                                             # the strip on top: progress, what to do, the timer
WRONG = 2.0                                           # seconds added for a wrong answer
FLASH = 0.25                                          # how long a wrong tile stays red
DOT = 15                                              # how big the dots in Follow the dots are
UNTIMED = {"play", "repeat", "mark", "move", "pick", "show", "recall", "odd"}     # no clock: only the level counts
KEYS = {Qt.Key_Left: "left", Qt.Key_A: "left", Qt.Key_Right: "right", Qt.Key_D: "right", Qt.Key_Down: "down",
        Qt.Key_S: "down", Qt.Key_Up: "up", Qt.Key_W: "up", Qt.Key_Space: "up", Qt.Key_Return: "up", Qt.Key_Enter: "up"}
INKS = {"Red": (244, 63, 94), "Blue": (59, 130, 246), "Green": (34, 197, 94), "Yellow": (250, 204, 21)}


class Arena(QWidget):
    """All the games on one canvas. `state` says which one is running, "idle" when none is."""
    TARGETS = 15                                      # target rush
    WORDS = 15                                        # colour match
    SUMS = 3                                          # quick sums, for each level

    def __init__(self, page):
        super().__init__()
        self.page, self.db = page, page.db
        self.setMinimumHeight(360)
        self.setFocusPolicy(Qt.StrongFocus)           # the record games use the keyboard
        self.timer = QTimer(self)                     # the next step of a game that shows you something first
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.next_step)
        self.ticker = QTimer(self)                    # redraws the live timer
        self.ticker.setInterval(33)
        self.ticker.timeout.connect(self.tick)
        self.reset("idle", "Pick a game below")

    # -- shared -----------------------------------------------------------
    def reset(self, state, text=""):
        """Ends whatever was running and starts `state` with the clock at 0."""
        self.timer.stop()
        self.state, self.text = state, text
        self.hits, self.penalty, self.bad, self.bad_until = 0, 0.0, None, 0.0
        self.target, self.order, self.lit, self.found = QPointF(), [], set(), set()
        self.side, self.count, self.limit, self.glow = 0, 0, 0.0, None
        self.t0 = time.perf_counter()
        self.run, self.again, self.paused = None, None, False
        self.ticker.setInterval(33)
        if state in ("idle", "wait"):
            self.ticker.stop()
        else:
            self.ticker.start()
        self.update()

    def next_step(self):
        step = {"wait": self.go, "show": self.hide_tiles, "play": self.play_step, "mark": self.dots_go,
                "move": self.dots_stop}.get(self.state)
        if step:
            step()
            self.update()

    def tick(self):
        if self.state == "arcade":
            return self.tick_run()
        if self.state == "move":
            now = time.perf_counter()
            self.move_dots(min(0.05, now - self.moved))
            self.moved = now
        if self.limit and self.elapsed() >= self.limit:
            return self.game_over({"hunt": "hunt", "sums": "sums"}[self.state], "Out of time! ")
        self.update()

    def countdown(self, seconds):
        """Starts a fresh countdown. Running out of it ends the game."""
        self.limit, self.penalty, self.t0 = seconds, 0.0, time.perf_counter()

    def game_over(self, game, why=""):
        """For the games with levels: your score is the level you reached."""
        self.finish(game, self.hits + 1, f"{why}You reached level {self.hits + 1}")

    def elapsed(self):
        return time.perf_counter() - self.t0 + self.penalty

    def finish(self, game, score, text):
        old = logic.best(self.db, game)
        logic.save_score(self.db, game, score)
        better = old is None or (score > old if game in logic.HIGHER else score < old)
        word = "record" if game in logic.RECORDS else "best"
        self.reset("idle", text + (f"\nNew {word}!" if better else f"\n{word.capitalize()}: {logic.score_text(game, old)}"))
        self.page.refresh()

    def wrong(self, what, penalty=0.0):
        self.bad, self.bad_until = what, time.perf_counter() + FLASH
        self.penalty += penalty

    def hideEvent(self, e):
        """Going to another page stops the game, so the clock never runs while you can't see it. A record run waits."""
        if self.state == "arcade":
            self.pause()
        elif self.state != "idle":
            self.reset("idle", "Pick a game below")
        super().hideEvent(e)

    # -- the record games: see arcade.py ----------------------------------------
    def runner(self):
        self.launch("runner")

    def flyer(self):
        self.launch("flyer")

    def tower(self):
        self.launch("tower")

    def launch(self, game, wait=True):
        """Gets a run ready. It waits for your first press, unless you just asked for another go."""
        self.reset("arcade")
        self.game, self.record = game, logic.best(self.db, game) or 0
        self.run = {"runner": arcade.Runner, "flyer": arcade.Flyer, "tower": arcade.Tower}[game]()
        self.crashed = 0.0
        self.ticker.setInterval(16)
        self.setFocus()
        self.pause("Press Space or click to start")
        if not wait:
            self.carry_on()

    def pause(self, text="Paused. Press Space or click to carry on"):
        if not self.paused:
            self.paused, self.text = True, text
            self.ticker.stop()
            self.update()

    def carry_on(self):
        self.paused, self.moved = False, time.perf_counter()
        if not self.run.dead:
            self.run.wake()
        self.ticker.start()

    def tick_run(self):
        now = time.perf_counter()
        dt, self.moved = min(0.05, now - self.moved), now
        if not self.run.dead:
            self.run.step(dt)
        else:
            self.crashed += dt
            if self.crashed > 0.7:                    # long enough to see what you hit
                return self.end_run()
        self.update()

    def end_run(self):
        game, score = self.game, self.run.score
        if score:
            self.finish(game, score, logic.score_text(game, score))
        else:
            self.reset("idle", logic.score_text(game, 0))
        self.again, self.again_from = game, time.perf_counter() + 0.3    # so a late press doesn't skip the score

    def replay(self):
        if time.perf_counter() >= self.again_from:
            self.launch(self.again, wait=False)

    def keyPressEvent(self, e):
        key = KEYS.get(e.key())
        if self.state == "arcade" and (key or e.key() == Qt.Key_P):
            if e.isAutoRepeat() or self.run.dead and not self.paused:
                return
            if self.paused:
                self.carry_on()
            elif key:
                self.run.press(key)
            else:
                self.pause()
        elif self.again and e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if not e.isAutoRepeat():
                self.replay()
        else:
            super().keyPressEvent(e)

    def focusOutEvent(self, e):
        """Clicking on something else pauses the run."""
        if self.state == "arcade":
            self.pause()
        super().focusOutEvent(e)

    def field(self):
        """(scale, left, top) of the field the record games are drawn on."""
        k = min(self.width() / arcade.W, (self.height() - HEAD) / arcade.H)
        return k, (self.width() - arcade.W * k) / 2, HEAD + (self.height() - HEAD - arcade.H * k) / 2

    def draw_run(self, p):
        score, record = self.run.score, self.record
        strip = QRectF(16, 6, self.width() - 32, HEAD - 10)
        beaten = 0 < record < score
        self.write(p, strip, logic.score_text(self.game, score), 15, bold=True, color=ui.LIME, align=Qt.AlignLeft | Qt.AlignVCenter)
        self.write(p, strip, "New record!" if beaten else self.run.hint, 12, color=ui.LIME if beaten else ui.MUTED)
        self.write(p, strip, f"Record: {record:.0f}" if record else "No record yet", 12, align=Qt.AlignRight | Qt.AlignVCenter)
        k, x, y = self.field()
        p.save()
        p.translate(x, y)
        p.scale(k, k)
        p.setClipRect(QRectF(0, 0, arcade.W, arcade.H))
        self.run.draw(p)
        p.restore()
        if self.paused:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 150))
            p.drawRoundedRect(QRectF(0, HEAD, self.width(), self.height() - HEAD), 14, 14)
            self.write(p, QRectF(0, HEAD, self.width(), self.height() - HEAD), self.text, 20, bold=True)

    # -- the board: `side` by `side` square tiles, numbered from 0 ------------
    def tile(self, i):
        room = min(self.width() - 24, self.height() - HEAD - 12)
        step = room / self.side
        x = (self.width() - room) / 2 + (i % self.side) * step
        return QRectF(x + 3, HEAD + (i // self.side) * step + 3, step - 6, step - 6)

    def tile_at(self, pos):
        return next((i for i in range(self.side ** 2) if self.tile(i).contains(pos)), None)

    # -- reaction test ------------------------------------------------------
    def reaction(self):
        self.reset("wait", "Wait for green…")
        self.timer.start(random.randint(1200, 3500))

    def go(self):
        self.state, self.text = "go", "CLICK!"
        self.t0 = time.perf_counter()
        self.repaint()                                # draw now, so timing is fair
        self.t0 = time.perf_counter()
        self.ticker.start()

    # -- target rush ----------------------------------------------------------
    def rush(self):
        self.reset("rush")
        self.place()

    def place(self):
        self.target = QPointF(random.randint(40, max(41, self.width() - 40)),
                              random.randint(HEAD + 30, max(HEAD + 31, self.height() - 40)))

    # -- number hunt --------------------------------------------------------
    def hunt(self):
        self.reset("hunt")
        self.new_hunt()

    def new_hunt(self):
        """Bigger boards and less time for each number as the levels go up. `hits` counts the levels done."""
        self.side = 3 if self.hits < 2 else 4 if self.hits < 5 else 5 if self.hits < 9 else 6
        n = self.side ** 2
        self.order, self.count = random.sample(range(1, n + 1), n), 0
        self.countdown(n * 2.5 * 0.94 ** self.hits)

    # -- repeat the order -----------------------------------------------------
    def order_game(self):
        self.reset("play")
        self.side, self.order = 3, [random.randrange(9) for _ in range(2)]
        self.new_order()

    def new_order(self):
        """The same order again with one more tile on the end."""
        last = self.order[-1]
        self.order.append(random.choice([i for i in range(9) if i != last]))
        self.state, self.count, self.glow = "play", 0, None
        self.timer.start(700)

    def play_step(self):
        """Lights the next tile, or turns it off again, until the whole order was shown."""
        if self.glow is not None:
            self.glow = None
            self.count += 1
            if self.count == len(self.order):
                self.state, self.count = "repeat", 0
            else:
                self.timer.start(180)
        else:
            self.glow = self.order[self.count]
            self.timer.start(480)

    # -- follow the dots ------------------------------------------------------
    def dots_game(self):
        self.reset("mark")
        self.new_dots()

    def new_dots(self):
        """More dots to follow, more dots in all, and faster ones, as the levels go up."""
        mine, total = min(2 + self.hits // 2, 6), min(7 + self.hits // 2, 14)
        speed = min(110 + 18 * self.hits, 330)
        self.dots = []
        while len(self.dots) < total:
            x, y = random.uniform(DOT, self.width() - DOT), random.uniform(HEAD + DOT, self.height() - DOT)
            if all(math.hypot(x - d[0], y - d[1]) > 2.6 * DOT for d in self.dots):
                turn = random.uniform(0, 2 * math.pi)
                self.dots.append([x, y, speed * math.cos(turn), speed * math.sin(turn)])
        self.lit, self.found, self.state = set(range(mine)), set(), "mark"
        self.timer.start(1800)

    def dots_go(self):
        self.state, self.moved = "move", time.perf_counter()
        self.timer.start(5000)

    def dots_stop(self):
        self.state = "pick"

    def move_dots(self, dt):
        """Straight lines that bounce off the edges and off each other, so dots never sit on top of one another."""
        for d in self.dots:
            d[0], d[1] = d[0] + d[2] * dt, d[1] + d[3] * dt
            for k, low, high in ((0, DOT, self.width() - DOT), (1, HEAD + DOT, self.height() - DOT)):
                if d[k] < low or d[k] > high:
                    d[k + 2] = abs(d[k + 2]) if d[k] < low else -abs(d[k + 2])
                    d[k] = max(low, min(high, d[k]))
        for i, a in enumerate(self.dots):
            for b in self.dots[:i]:
                dx, dy = b[0] - a[0], b[1] - a[1]
                if math.hypot(dx, dy) < 2.2 * DOT and (b[2] - a[2]) * dx + (b[3] - a[3]) * dy < 0:
                    a[2:], b[2:] = b[2:], a[2:]

    # -- quick sums -------------------------------------------------------------
    def sums(self):
        self.reset("sums")
        self.count = 0
        self.new_sum()

    def new_sum(self):
        """Three sums a level: adding, then taking away, times tables, and bigger numbers."""
        r, lv = random.randint, self.hits + 1
        if lv <= 2:
            a, b = r(3, 12), r(3, 12)
            self.word, right, limit = f"{a} + {b}", a + b, 8
        elif lv <= 4:
            a, b = r(21, 79), r(11, 20)
            self.word, right, limit = (f"{a} + {b}", a + b, 12) if r(0, 1) else (f"{a} − {b}", a - b, 12)
        elif lv <= 6:
            a, b = r(3, 9), r(3, 9)
            self.word, right, limit = f"{a} × {b}", a * b, 9
        else:
            a, b, c = r(12, 29), r(3, 9), r(5, 30)
            self.word, right, limit = random.choice([(f"{a} × {b}", a * b), (f"{b} × {b + 1} + {c}", b * (b + 1) + c),
                                                     (f"{a * 9} − {a + c}", a * 8 - c)]) + (max(7, 16 - (lv - 7)),)
        near = [right + d for d in (-10, -2, -1, 1, 2, 10) if right + d > 0]
        self.choices = random.sample([right] + random.sample(near, 3), 4)
        self.right = self.choices.index(right)
        self.countdown(limit)

    # -- colour match -------------------------------------------------------
    def colours(self):
        self.reset("colours")
        self.word, self.ink = "", ""
        self.new_word()

    def new_word(self):
        last = (self.word, self.ink)
        while (self.word, self.ink) == last or (self.word == self.ink and random.random() < 0.8):
            self.word, self.ink = random.choice(list(INKS)), random.choice(list(INKS))

    def answer(self, i):
        """Where the button for colour number `i` is."""
        w = min(150.0, (self.width() - 24) / len(INKS))
        x = (self.width() - w * len(INKS)) / 2 + i * w
        return QRectF(x + 5, self.height() - 76, w - 10, 52)

    # -- memory tiles ---------------------------------------------------------
    def memory(self):
        self.reset("show")
        self.new_tiles()

    def new_tiles(self):
        """Level 1 has 3 tiles, and each level adds one. `hits` counts the levels done."""
        self.state, self.found = "show", set()
        self.side = 4 if self.hits < 5 else 5
        n = min(3 + self.hits, 14)
        self.lit = set(random.sample(range(self.side ** 2), n))
        self.timer.start(800 + 150 * n)

    def hide_tiles(self):
        self.state = "recall"
        self.update()

    # -- odd one out ----------------------------------------------------------
    def odd_game(self):
        self.reset("odd")
        self.new_odd()

    def new_odd(self):
        """More tiles, and shades that are harder to tell apart, as the levels go up. `hits` counts the levels done."""
        self.side = min(3 + self.hits // 3, 6)
        self.odd_one = random.randrange(self.side ** 2)
        hue, light, gap = random.random(), random.uniform(0.42, 0.5), max(0.012, 0.15 * 0.88 ** self.hits)
        self.shades = (QColor.fromHslF(hue, 0.55, light), QColor.fromHslF(hue, 0.55, light + gap))

    # -- clicks -----------------------------------------------------------------
    def mousePressEvent(self, e):
        pos, now = e.position(), time.perf_counter()
        if self.state == "arcade":
            if self.paused:
                self.carry_on()
            elif not self.run.dead:
                k, x, y = self.field()
                self.run.click((pos.x() - x) / k, (pos.y() - y) / k)
        elif self.again:
            self.replay()
        elif self.state == "wait":
            self.reset("idle", "Too early! Try again.")
        elif self.state == "go":
            ms = (now - self.t0) * 1000
            self.finish("reaction", ms, f"{ms:.0f} ms")
        elif self.state == "rush":
            d = pos - self.target
            if d.x() ** 2 + d.y() ** 2 <= 30 ** 2:
                self.hits += 1
                if self.hits >= self.TARGETS:
                    return self.timed("rush", f"for {self.TARGETS} targets")
                self.place()
        elif self.state == "hunt":
            i = self.tile_at(pos)
            if i is not None and self.order[i] == self.count + 1:
                self.count += 1
                if self.count == len(self.order):
                    self.hits += 1
                    self.new_hunt()
            elif i is not None and self.order[i] > self.count:
                self.wrong(i, WRONG)
        elif self.state == "repeat":
            i = self.tile_at(pos)
            if i is not None and i != self.order[self.count]:
                return self.game_over("order_game")
            if i is not None:
                self.count += 1
                self.bad, self.bad_until = i, now + FLASH
                if self.count == len(self.order):
                    self.hits += 1
                    self.new_order()
        elif self.state == "pick":
            away, i = min((math.hypot(pos.x() - d[0], pos.y() - d[1]), n) for n, d in enumerate(self.dots))
            if away <= DOT + 6 and i not in self.lit:
                return self.game_over("dots_game")
            if away <= DOT + 6:
                self.found.add(i)
                if self.found == self.lit:
                    self.hits += 1
                    self.new_dots()
        elif self.state == "sums":
            i = next((n for n in range(4) if self.answer(n).contains(pos)), None)
            if i is not None and i != self.right:
                return self.game_over("sums", f"{self.word} = {self.choices[self.right]}\n")
            if i is not None:
                self.count += 1
                if self.count == self.SUMS:
                    self.hits, self.count = self.hits + 1, 0
                self.new_sum()
        elif self.state == "colours":
            i = next((n for n in range(len(INKS)) if self.answer(n).contains(pos)), None)
            if i is not None and list(INKS)[i] == self.ink:
                self.hits += 1
                if self.hits >= self.WORDS:
                    return self.timed("colours", f"for {self.WORDS} words")
                self.new_word()
            elif i is not None:
                self.wrong(i, WRONG)
        elif self.state == "recall":
            i = self.tile_at(pos)
            if i in self.lit:
                self.found.add(i)
                if self.found == self.lit:
                    self.hits += 1
                    self.new_tiles()
            elif i is not None:
                return self.game_over("memory")
        elif self.state == "odd":
            i = self.tile_at(pos)
            if i == self.odd_one:
                self.hits += 1
                self.new_odd()
            elif i is not None:
                return self.game_over("odd_game")
        self.update()

    def timed(self, game, what):
        s = self.elapsed()
        self.finish(game, s, f"{s:.2f} s {what}")

    # -- drawing ------------------------------------------------------------
    def header(self):
        """(progress, what to do) for the running game."""
        return {
            "rush": (f"{self.hits} / {self.TARGETS}", "Click the targets"),
            "hunt": (f"Level {self.hits + 1}", f"Find {self.count + 1}"),
            "play": (f"Level {self.hits + 1}", "Watch the order"),
            "repeat": (f"Level {self.hits + 1}", f"Now repeat it: {self.count} / {len(self.order)}"),
            "mark": (f"Level {self.hits + 1}", f"Remember the {len(self.lit)} green dots"),
            "move": (f"Level {self.hits + 1}", "Follow them"),
            "pick": (f"Level {self.hits + 1}", f"Click the {len(self.lit)} dots you followed"),
            "sums": (f"Level {self.hits + 1}", f"Sum {self.count + 1} of {self.SUMS}"),
            "colours": (f"{self.hits} / {self.WORDS}", "Which colour is it written in?"),
            "show": (f"Level {self.hits + 1}", "Remember these tiles"),
            "recall": (f"Level {self.hits + 1}", f"Click the {len(self.lit)} tiles"),
            "odd": (f"Level {self.hits + 1}", "Click the odd one out"),
        }[self.state]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor({"wait": "#5a2630", "go": "#1f7a55"}.get(self.state, ui.BG)))
        p.drawRoundedRect(self.rect(), 14, 14)
        if self.state == "arcade":
            return self.draw_run(p)
        if self.again:
            self.write(p, QRectF(0, self.height() - 60, self.width(), 40), "Press Space or click to play again", 13, color=ui.MUTED)
        if self.state in ("idle", "wait", "go"):
            text = self.text + (f"\n{self.elapsed() * 1000:.0f} ms" if self.state == "go" else "")
            return self.write(p, self.rect(), text, 22, bold=True)
        progress, todo = self.header()
        strip = QRectF(16, 6, self.width() - 32, HEAD - 10)
        self.write(p, strip, progress, 12, align=Qt.AlignLeft | Qt.AlignVCenter)
        self.write(p, strip, todo, 12, color=ui.MUTED)
        late = self.penalty and time.perf_counter() < self.bad_until
        left = self.limit - self.elapsed()
        clock = f"{max(0.0, left):.1f} s left" if self.limit else f"{self.elapsed():.1f} s"
        if self.state in UNTIMED:
            clock = ""
        self.write(p, strip, clock, 15, bold=True, color=ui.BAD if late or (self.limit and left < 3) else ui.LIME,
                   align=Qt.AlignRight | Qt.AlignVCenter)
        {"rush": self.draw_rush, "hunt": self.draw_hunt, "play": self.draw_order, "repeat": self.draw_order,
         "mark": self.draw_dots, "move": self.draw_dots, "pick": self.draw_dots, "sums": self.draw_sums, "colours": self.draw_colours,
         "show": self.draw_memory, "recall": self.draw_memory, "odd": self.draw_odd}[self.state](p)

    def write(self, p, where, text, size, bold=False, color=None, align=Qt.AlignCenter):
        p.setPen(QColor(color or ui.TEXT))
        p.setFont(QFont("Segoe UI", size, QFont.Bold if bold else QFont.Normal))
        p.drawText(where, align, text)

    def box(self, p, where, color, i=None):
        """A tile, red for a moment if it was a wrong click."""
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ui.BAD if i is not None and i == self.bad and time.perf_counter() < self.bad_until else color))
        p.drawRoundedRect(where, 8, 8)

    def draw_rush(self, p):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ui.WARN))
        p.drawEllipse(self.target, 26, 26)
        p.setBrush(QColor(ui.BG))
        p.drawEllipse(self.target, 10, 10)

    def draw_hunt(self, p):
        for i, n in enumerate(self.order):
            done = n <= self.count
            self.box(p, self.tile(i), ui.SEL2 if done else ui.PANEL2, i)
            self.write(p, self.tile(i), str(n), 16, bold=True, color=ui.FAINT2 if done else ui.TEXT)

    def draw_order(self, p):
        now = time.perf_counter()
        for i in range(9):
            on = i == self.glow or (i == self.bad and now < self.bad_until)       # shown, or just clicked
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ui.LIME if on else ui.PANEL2))
            p.drawRoundedRect(self.tile(i), 8, 8)

    def draw_dots(self, p):
        on = self.lit if self.state == "mark" else self.found
        p.setPen(Qt.NoPen)
        for i, d in enumerate(self.dots):
            p.setBrush(QColor(ui.LIME if i in on else ui.MUTED))
            p.drawEllipse(QPointF(d[0], d[1]), DOT, DOT)

    def draw_sums(self, p):
        self.write(p, QRectF(0, HEAD, self.width(), self.height() - HEAD - 80), self.word, 44, bold=True)
        for i, n in enumerate(self.choices):
            self.box(p, self.answer(i), ui.PANEL2)
            self.write(p, self.answer(i), str(n), 15, bold=True)

    def draw_colours(self, p):
        self.write(p, QRectF(0, HEAD, self.width(), self.height() - HEAD - 80), self.word.upper(), 44, bold=True,
                   color=QColor(*INKS[self.ink]))
        for i, name in enumerate(INKS):
            self.box(p, self.answer(i), ui.PANEL2, i)
            self.write(p, self.answer(i), name, 13, bold=True)

    def draw_memory(self, p):
        on = self.lit if self.state == "show" else self.found
        for i in range(self.side ** 2):
            self.box(p, self.tile(i), ui.LIME if i in on else ui.PANEL2)

    def draw_odd(self, p):
        for i in range(self.side ** 2):
            self.box(p, self.tile(i), self.shades[i == self.odd_one])
