"""The record games: one run, faster and faster, until you crash. Your score is how far you got.

Each game draws on a W by H field that the canvas scales to fit, so a run is the same in any window size."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF

from ...core import ui

W, H = 720, 300
GOLD = "#facc15"


def fade(start, end, x, pace):
    """Goes from `start` towards `end` as x grows. Quick at first, then slower, and it never quite gets there."""
    return end + (start - end) * math.exp(-x / pace)


class Run:
    """One go at a game. `step` moves it on, `press` is a key and `click` a mouse click."""
    hint = ""

    def __init__(self):
        self.t, self.dead = 0.0, False

    def wake(self):
        """The press that starts the run, or carries on after a pause."""

    def click(self, x, y):
        self.press("up")


class Runner(Run):
    """Three lanes. Go round the red blocks, jump the low orange bars and duck under the high blue ones."""
    hint = "← → change lane    ↑ jump    ↓ duck"
    JUMP, DUCK, COIN, VIEW = 0.55, 0.5, 5, 60

    def __init__(self):
        super().__init__()
        self.dist, self.coins_got = 0.0, 0
        self.lane, self.x = 1, 1.0                    # the lane you are going to, and where you are on the way there
        self.air, self.ducked, self.queued = None, 0.0, False
        self.rows, self.coins = [], []                # [distance, [what is in each lane]] and [distance, lane]
        self.path, self.next = 1, 32.0
        self.spawn()

    @property
    def score(self):
        return int(self.dist) + self.COIN * self.coins_got

    @property
    def speed(self):
        return fade(15, 40, self.t, 38) + 0.05 * self.t

    @property
    def height(self):
        """How high the feet are: 0 on the ground, 1 at the top of a jump."""
        return 0.0 if self.air is None else 4 * (self.air / self.JUMP) * (1 - self.air / self.JUMP)

    def spawn(self):
        """Adds rows up ahead. `path` moves one lane at most each row and is never blocked, so there is always a way."""
        hard = fade(0, 1, self.t, 30)
        while self.next < self.dist + self.VIEW + 10:
            self.path = max(0, min(2, self.path + random.choice((-1, 0, 1))))
            row = []
            for i in range(3):
                if i == self.path:
                    row.append(None if random.random() < 0.7 - 0.35 * hard else random.choice(("low", "high")))
                else:
                    row.append("block" if random.random() < 0.4 + 0.4 * hard else random.choice((None, "low", "high")))
            self.rows.append([self.next, row])
            gap = self.speed * fade(1.2, 0.45, self.t, 34)
            if random.random() < 0.6:
                lane = random.randrange(3)
                self.coins += [[self.next + gap * part, lane] for part in (0.35, 0.5, 0.65)]
            self.next += gap

    def press(self, key):
        if key in ("left", "right"):
            self.lane = max(0, min(2, self.lane + (1 if key == "right" else -1)))
        elif key == "down":
            self.air, self.queued, self.ducked = None, False, self.DUCK       # in the air it drops you at once
        elif self.air is None:
            self.air, self.ducked = 0.0, 0.0
        else:
            self.queued = self.air > self.JUMP - 0.18                          # a little early still counts

    def click(self, x, y):
        self.press("left" if x < W / 3 else "right" if x > W * 2 / 3 else "up" if y < H * 0.7 else "down")

    def step(self, dt):
        before = self.dist
        self.dist += self.speed * dt
        self.t += dt
        self.ducked = max(0.0, self.ducked - dt)
        if self.air is not None:
            self.air += dt
            if self.air >= self.JUMP:
                self.air, self.queued = (0.0 if self.queued else None), False
        self.x += max(-10 * dt, min(10 * dt, self.lane - self.x))
        here = round(self.x)
        for z, row in self.rows:
            if before < z <= self.dist:
                what = row[here]
                if what == "block" or (what == "low" and self.height < 0.35) or (what == "high" and not self.ducked):
                    self.dead, self.dist = True, z - 0.6                       # stop in front of it, so you see what it was
                    return
        for c in self.coins[:]:
            if before < c[0] <= self.dist and c[1] == here:
                self.coins.remove(c)
                self.coins_got += 1
        self.rows = [r for r in self.rows if r[0] > self.dist - 1.4]
        self.coins = [c for c in self.coins if c[0] > self.dist - 1.4]
        self.spawn()

    @staticmethod
    def at(z, lane, up=0.0):
        """Where a spot on the road is drawn: `z` metres ahead, `up` above the ground."""
        k = 1 / (1 + 0.07 * z)
        return QPointF(W / 2 + (lane - 1) * 170 * k, 64 + (206 - 75 * up) * k)

    def slab(self, p, z, lane, low, high, color):
        """An obstacle: a front, and a lighter top that gives it depth."""
        a, b = lane - 0.42, lane + 0.42
        c = QColor(color)
        p.setBrush(c.lighter(135))
        p.drawPolygon(QPolygonF([self.at(z, a, high), self.at(z, b, high), self.at(z + 1.5, b, high), self.at(z + 1.5, a, high)]))
        p.setBrush(c)
        p.drawRect(QRectF(self.at(z, a, high), self.at(z, b, low)))

    def draw(self, p):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ui.PANEL2))
        near, far = -1.6, self.VIEW
        p.drawPolygon(QPolygonF([self.at(near, -0.5), self.at(near, 2.5), self.at(far, 2.5), self.at(far, -0.5)]))
        p.setPen(QPen(QColor(ui.LINE2), 1.5))
        z = 8 - self.dist % 8
        while z < far:                                # lines across the road, so you feel the speed
            p.drawLine(self.at(z, -0.5), self.at(z, 2.5))
            z += 8
        for lane in (0.5, 1.5):
            p.drawLine(self.at(near, lane), self.at(far, lane))
        p.setPen(Qt.NoPen)
        things = [(z - self.dist, lane, what) for z, row in self.rows for lane, what in enumerate(row) if what]
        things += [(z - self.dist, lane, "coin") for z, lane in self.coins]
        things.append((0.0, self.x, "you"))
        for z, lane, what in sorted(things, key=lambda t: -t[0]):
            if z > far:
                continue
            if what == "you":
                self.draw_you(p)
            elif what == "coin":
                r = 11 / (1 + 0.07 * z)
                p.setBrush(QColor(GOLD))
                p.drawEllipse(self.at(z, lane, 0.4), r, r)
            elif what == "block":
                self.slab(p, z, lane, 0, 1.25, ui.BAD)
            elif what == "low":
                self.slab(p, z, lane, 0, 0.35, ui.WARN)
            else:
                p.setBrush(QColor(ui.LINE2))
                for post in (lane - 0.42, lane + 0.36):
                    p.drawRect(QRectF(self.at(z, post, 1.4), self.at(z, post + 0.06, 0)))
                self.slab(p, z, lane, 0.75, 1.4, ui.CYAN)

    def draw_you(self, p):
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawEllipse(self.at(0, self.x), 30, 8)
        feet = self.at(0, self.x, self.height)
        tall = 26 if self.ducked else 52
        p.setBrush(QColor(ui.LIME))
        p.drawRoundedRect(QRectF(feet.x() - 17, feet.y() - tall, 34, tall), 13, 13)
        p.drawEllipse(QPointF(feet.x(), feet.y() - tall - 11), 13, 13)


class Flyer(Run):
    """Every press flaps upwards. Get through the gaps, which get smaller, closer to you sooner, and then start to move."""
    hint = "Space or click to flap"
    X, R, WIDE, APART = 150, 11, 46, 235

    def __init__(self):
        super().__init__()
        self.y, self.v, self.score = H / 2, 0.0, 0
        self.gates = []                               # [x, middle of the gap, size of the gap, how far it moves]
        self.made = 0
        self.spawn(460)

    def spawn(self, x):
        while x < W + self.APART:
            last = self.gates[-1][1] if self.gates else H / 2
            size = fade(145, 84, self.made, 22)
            moves = min(32, max(0, self.made - 10) * 2.5)
            edge = size / 2 + moves + 12
            middle = max(edge, min(H - edge, last + random.uniform(-105, 105)))
            self.gates.append([x, middle, size, moves])
            self.made += 1
            x += self.APART

    @property
    def speed(self):
        return fade(165, 320, self.score, 30)

    def gap(self, gate):
        """(top, bottom) of the gap right now."""
        middle = gate[1] + gate[3] * math.sin(1.6 * self.t + gate[1])
        return middle - gate[2] / 2, middle + gate[2] / 2

    def wake(self):
        self.press("up")

    def press(self, key):
        if key == "up":
            self.v = -290.0

    def step(self, dt):
        self.t += dt
        self.v += 900 * dt
        self.y = max(self.R, self.y + self.v * dt)
        if self.y >= H - self.R:
            self.y, self.dead = H - self.R, True
            return
        move = self.speed * dt
        for g in self.gates:
            ahead = g[0] + self.WIDE >= self.X
            g[0] -= move
            top, bottom = self.gap(g)
            if g[0] - self.R < self.X < g[0] + self.WIDE + self.R and not top + self.R <= self.y <= bottom - self.R:
                self.dead = True
                return
            if ahead and g[0] + self.WIDE < self.X:
                self.score += 1
        self.gates = [g for g in self.gates if g[0] > -self.WIDE - 20]
        self.spawn(self.gates[-1][0] + self.APART)

    def draw(self, p):
        p.setPen(Qt.NoPen)
        for g in self.gates:
            top, bottom = self.gap(g)
            p.setBrush(QColor(ui.ACCENT))
            p.drawRoundedRect(QRectF(g[0], -12, self.WIDE, top + 12), 8, 8)
            p.drawRoundedRect(QRectF(g[0], bottom, self.WIDE, H - bottom + 12), 8, 8)
        p.setBrush(QColor(ui.LIME))
        p.drawEllipse(QPointF(self.X, self.y), self.R + 1, self.R + 1)
        wing = -7 if self.v < 0 else 5
        p.drawPolygon(QPolygonF([QPointF(self.X - 4, self.y - 3), QPointF(self.X - 21, self.y - wing), QPointF(self.X - 5, self.y + 6)]))
        p.setBrush(QColor(ui.BG))
        p.drawEllipse(QPointF(self.X + 5, self.y - 3), 2.5, 2.5)


class Tower(Run):
    """Drop each block on the last one. What hangs over is cut off, so the tower gets thinner and the blocks faster."""
    hint = "Space or click to drop the block"
    TALL, WIDEST, CLOSE = 24, 200, 5

    def __init__(self):
        super().__init__()
        self.blocks = [[(W - self.WIDEST) / 2, self.WIDEST]]                    # [left, width]
        self.bits = []                                # cut-off pieces on their way down: [x, width, level, fallen, speed]
        self.perfect, self.shown, self.cam = 0, 0.0, 0.0
        self.new_block()

    @property
    def score(self):
        return len(self.blocks) - 1

    def new_block(self):
        wide, right = self.blocks[-1][1], self.score % 2
        self.x, self.way = (W - 30 - wide if right else 30.0), (-1 if right else 1)

    @property
    def speed(self):
        return fade(210, 560, self.score, 28)

    def press(self, key):
        if key not in ("up", "down"):
            return
        left, wide = self.blocks[-1]
        level = len(self.blocks)
        a, b = max(left, self.x), min(left + wide, self.x + wide)
        if b <= a:
            self.dead = True
            return
        if abs(self.x - left) <= self.CLOSE:
            self.perfect, self.shown = self.perfect + 1, 0.8
            grow = min(14, self.WIDEST - wide) if self.perfect >= 3 else 0      # three in a row and you win some back
            self.blocks.append([left - grow / 2, wide + grow])
        else:
            self.perfect, self.shown = 0, 0.0
            self.blocks.append([a, b - a])
            self.bits.append([self.x if self.x < left else b, wide - (b - a), level, 0.0, 0.0])
        self.new_block()

    def step(self, dt):
        self.t += dt
        self.shown = max(0.0, self.shown - dt)
        self.x += self.way * self.speed * dt
        low, high = 30, W - 30 - self.blocks[-1][1]
        if self.x < low or self.x > high:
            self.x, self.way = (low, 1) if self.x < low else (high, -1)
        self.cam += (max(0, len(self.blocks) - 6) * self.TALL - self.cam) * min(1, 8 * dt)
        for bit in self.bits:
            bit[4] += 900 * dt
            bit[3] += bit[4] * dt
        self.bits = [bit for bit in self.bits if bit[3] < H]

    def draw(self, p):
        p.setPen(Qt.NoPen)

        def block(x, wide, level, fallen=0.0, alpha=1.0):
            y = H - 34 - level * self.TALL + self.cam + fallen
            if -self.TALL < y < H:
                p.setBrush(QColor.fromHslF((0.72 + level * 0.025) % 1, 0.65, 0.62, alpha))
                p.drawRoundedRect(QRectF(x, y, wide, self.TALL - 2), min(4, wide / 2), 4)
        for level, (x, wide) in enumerate(self.blocks):
            block(x, wide, level)
        for x, wide, level, fallen, _ in self.bits:
            block(x, wide, level, fallen, 0.5)
        block(self.x, self.blocks[-1][1], len(self.blocks))
        if self.shown:
            f = p.font()
            f.setPointSize(15)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(ui.LIME))
            p.drawText(QRectF(0, 4, W, 30), Qt.AlignCenter, "Perfect!" + (f" ×{self.perfect}" if self.perfect > 1 else ""))
