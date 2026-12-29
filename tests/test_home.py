import random
from datetime import date, timedelta

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QHideEvent
from PySide6.QtTest import QTest

from mcc.modules.home import HomePage, logic


def test_quote_changes_daily():
    d = date(2026, 11, 30)
    assert logic.quote(d) == logic.quote(d) != logic.quote(d + timedelta(days=1))


def test_badges_unlock_once_and_stay(db):
    logic.setup(db)
    assert logic.update_badges(db) == []
    db.set("pomodoros", 1)
    assert logic.update_badges(db) == ["First focus"]
    assert logic.update_badges(db) == []
    db.set("pomodoros", 0)
    assert "first_focus" in logic.earned(db)


def test_games(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(500, 260)
    a.reaction()
    QTest.mouseClick(a, Qt.LeftButton)
    assert "Too early" in a.text and not a.timer.isActive()
    a.reaction()
    a.timer.stop()
    a.go()
    QTest.qWait(30)
    QTest.mouseClick(a, Qt.LeftButton)
    assert logic.best(p.db, "reaction") >= 20
    a.rush()
    QTest.mouseClick(a, Qt.LeftButton, pos=QPoint(1, 1))       # a miss
    assert a.hits == 0
    for _ in range(a.TARGETS):
        QTest.mouseClick(a, Qt.LeftButton, pos=a.target.toPoint())
    assert a.state == "idle" and logic.best(p.db, "rush") > 0


def click(a, where):
    QTest.mouseClick(a, Qt.LeftButton, pos=where.center().toPoint() if hasattr(where, "center") else where)


def test_live_timer(make_page):
    a = make_page(HomePage).arena
    a.resize(600, 360)
    for start in (a.rush, a.hunt, a.colours, a.memory, a.odd_game, a.order_game, a.dots_game, a.sums):
        start()
        first = a.elapsed()
        QTest.qWait(20)
        assert a.ticker.isActive() and a.elapsed() > first >= 0
        a.grab()                                              # draws without errors
    a.reaction()
    assert not a.ticker.isActive()                            # nothing to time until it is green
    a.timer.stop()
    a.go()
    assert a.ticker.isActive()
    a.hideEvent(QHideEvent())                                 # leaving the page stops the game
    assert a.state == "idle" and not a.ticker.isActive() and not a.timer.isActive()


def test_number_hunt_has_levels(make_page):
    p = make_page(HomePage)
    logic.save_score(p.db, "numbers", 35.2)                   # an old time must not count as a level
    a = p.arena
    a.resize(600, 360)
    a.hunt()
    first = a.limit
    click(a, a.tile(a.order.index(7)))
    assert a.count == 0 and a.bad == a.order.index(7) and a.penalty == 2      # a wrong number costs time
    for level in range(3):
        assert a.hits == level and a.side == (3, 3, 4)[level]
        for n in range(1, a.side ** 2 + 1):
            click(a, a.tile(a.order.index(n)))
    assert a.hits == 3 and a.penalty == 0 and a.limit > first
    a.t0 -= a.limit                                           # time runs out
    a.tick()
    assert a.state == "idle" and "Out of time" in a.text and p.scores["hunt"].text() == "Best: level 4"


def test_repeat_the_order(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(600, 360)
    a.order_game()
    for level in range(3):
        shown = []
        assert len(a.order) == 3 + level
        click(a, a.tile(0))                                   # clicks while watching do nothing
        while a.state == "play":
            a.next_step()
            if a.glow is not None:
                shown.append(a.glow)
        assert shown == a.order
        for i in shown:
            click(a, a.tile(i))
    while a.state == "play":
        a.next_step()
    click(a, a.tile((a.order[0] + 1) % 9))
    assert a.state == "idle" and logic.best(p.db, "order_game") == 4


def test_follow_the_dots(make_page):
    from mcc.modules.home.games import DOT, HEAD
    p = make_page(HomePage)
    a = p.arena
    a.resize(600, 360)

    def round_():
        a.next_step()
        assert a.state == "move"
        for _ in range(300):
            a.move_dots(0.033)
        for d in a.dots:
            assert DOT <= d[0] <= 600 - DOT and HEAD + DOT <= d[1] <= 360 - DOT
        a.next_step()
        assert a.state == "pick"
    a.dots_game()
    for level in range(4):
        assert a.hits == level and len(a.lit) == 2 + level // 2
        round_()
        for i in list(a.lit):
            click(a, QPoint(round(a.dots[i][0]), round(a.dots[i][1])))
    round_()
    d = a.dots[-1]
    click(a, QPoint(round(d[0]), round(d[1])))
    assert a.state == "idle" and logic.best(p.db, "dots_game") == 5


def test_quick_sums(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(600, 360)
    a.sums()
    for n in range(3 * 9):                                    # nine levels, every kind of sum
        assert a.hits == n // 3 and len(set(a.choices)) == 4 and min(a.choices) > 0
        assert eval(a.word.replace("×", "*").replace("−", "-")) == a.choices[a.right]
        click(a, a.answer(a.right))
    click(a, a.answer((a.right + 1) % 4))
    assert a.state == "idle" and logic.best(p.db, "sums") == 10


def test_colour_match(make_page):
    from mcc.modules.home.games import INKS
    p = make_page(HomePage)
    a = p.arena
    a.resize(600, 360)
    a.colours()
    right = list(INKS).index(a.ink)
    click(a, a.answer((right + 1) % 4))
    assert a.hits == 0 and a.penalty == 2
    for _ in range(a.WORDS):
        click(a, a.answer(list(INKS).index(a.ink)))
    assert a.state == "idle" and logic.best(p.db, "colours") >= 2


def test_odd_one_out_goes_by_level(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(600, 360)
    logic.save_score(p.db, "odd", 31.5)                        # a time from the old version must not count as a level
    gaps = []
    for levels in (40, 2):
        a.odd_game()
        for _ in range(levels):
            gaps.append(a.shades[1].lightness() - a.shades[0].lightness())
            click(a, a.tile(a.odd_one))
        assert a.hits == levels and a.side == (6 if levels == 40 else 3)
        a.t0 -= 500                                           # being slow costs nothing
        a.tick()
        assert a.state == "odd"
        click(a, a.tile((a.odd_one + 1) % a.side ** 2))        # one wrong tile ends it
        assert a.state == "idle"
    assert gaps[0] > gaps[10] > gaps[20] and min(gaps) >= 2    # harder every level, but never impossible
    assert logic.best(p.db, "odd_game") == 41 and p.scores["odd_game"].text() == "Best: level 41"


def test_memory_tiles(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(600, 360)

    def miss():
        click(a, a.tile(next(i for i in range(a.side ** 2) if i not in a.lit)))
    a.memory()
    miss()
    assert a.state == "show"                                  # clicks while they are lit do nothing
    a.next_step()
    miss()
    assert a.state == "idle" and logic.best(p.db, "memory") == 1
    for levels in (7, 2):
        a.memory()
        for level in range(levels):
            assert len(a.lit) == 3 + level
            a.next_step()
            for i in list(a.lit):
                click(a, a.tile(i))
        a.next_step()
        miss()
    assert logic.best(p.db, "memory") == 8 and p.scores["memory"].text() == "Best: level 8"   # higher is better
    assert "Best: level 8" in a.text


def test_record_games_start_pause_and_replay(make_page):
    p = make_page(HomePage)
    a = p.arena
    a.resize(840, 360)
    for game in logic.RECORDS:
        p.play(game)
        assert a.state == "arcade" and a.paused and not a.ticker.isActive()       # waits for the first press
        QTest.keyClick(a, Qt.Key_Space)
        assert not a.paused and a.ticker.isActive()
        QTest.qWait(60)
        assert a.run.t > 0
        a.grab()                                              # draws without errors
        a.hideEvent(QHideEvent())                             # leaving the page pauses the run
        assert a.state == "arcade" and a.paused and not a.ticker.isActive()
        a.grab()
        QTest.mouseClick(a, Qt.LeftButton)
        assert not a.paused
        QTest.keyClick(a, Qt.Key_P)
        assert a.paused
    a.tower()                                                 # 3 blocks, then a miss
    a.carry_on()
    for _ in range(3):
        a.run.x = a.run.blocks[-1][0]
        QTest.keyClick(a, Qt.Key_Space)
    a.run.x = 0
    a.run.blocks[-1][0] = 400
    QTest.keyClick(a, Qt.Key_Space)
    assert a.run.dead and a.state == "arcade"                 # you see the crash first
    a.crashed = 1
    a.tick()
    assert a.state == "idle" and "3 blocks" in a.text and "New record!" in a.text
    assert logic.best(p.db, "tower") == 3 and p.scores["tower"].text() == "Record: 3 blocks"
    QTest.keyClick(a, Qt.Key_Space)
    assert a.state == "idle"                                  # too soon: that press was meant for the game
    a.again_from = 0
    QTest.keyClick(a, Qt.Key_Space)
    assert a.state == "arcade" and not a.paused and a.record == 3 and a.run.score == 0
    a.run.dead, a.crashed = True, 1
    a.tick()                                                  # nothing scored: the record stays
    assert a.text == "0 blocks" and logic.best(p.db, "tower") == 3
    a.rush()                                                  # other games still work, and Space no longer replays
    assert a.state == "rush" and a.again is None and a.run is None


def run_for(game, seconds, think=lambda g: None):
    for _ in range(int(seconds * 60)):
        think(game)
        game.step(1 / 60)
        if game.dead:
            break
    return game


def test_lane_runner_is_fair_and_gets_harder():
    from mcc.modules.home.arcade import Runner

    def think(g):
        z, row = next(r for r in g.rows if r[0] > g.dist)
        eta = (z - g.dist) / g.speed
        if row[g.lane] == "block":
            way = min((i for i in range(3) if row[i] != "block"), key=lambda i: abs(i - g.lane))
            g.press("right" if way > g.lane else "left")
        elif row[g.lane] == "low" and eta < 0.2 and g.height < 0.35:
            g.press("up")
        elif row[g.lane] == "high" and eta < 0.3 and not g.ducked:
            g.press("down")
    for seed in range(5):
        random.seed(seed)
        slow = Runner().speed
        g = run_for(Runner(), 60, think)
        assert not g.dead and g.score > 1000 and g.speed > 1.8 * slow
        assert all(any(w != "block" for w in row) for _, row in g.rows)            # never three blocks
        assert run_for(Runner(), 60).dead                                         # doing nothing loses
    for what, key in (("block", None), ("low", "up"), ("high", "down")):
        for press in {None, key}:
            g = Runner()
            g.rows, g.coins = [[2.0, [None, what, None]]], [[3.0, 1]]
            if press:
                g.press(press)
            run_for(g, 0.3)
            assert g.dead == (press is None) and g.coins_got == (0 if g.dead else 1)


def test_gap_flyer_and_tower_stack():
    from mcc.modules.home.arcade import Flyer, H, Tower

    def think(g):
        gate = next(q for q in g.gates if q[0] + g.WIDE + g.R > g.X)
        if g.y > g.gap(gate)[1] - g.R - 11:
            g.press("up")
    random.seed(1)
    start = Flyer()
    g = run_for(Flyer(), 25, think)
    assert g.score >= 10 and g.speed > start.speed and g.gates[-1][2] < start.gates[0][2]
    for _ in range(300):
        g.gates = g.gates[-1:]
        g.spawn(g.gates[-1][0] + g.APART)
        assert all(q[2] >= 84 and 0 < q[1] - q[2] / 2 - q[3] and q[1] + q[2] / 2 + q[3] < H for q in g.gates)
        g.gates[-1][0] = 0
    assert run_for(Flyer(), 5).dead                            # not flapping loses

    t = Tower()
    t.x = t.blocks[-1][0] + 30
    t.press("up")
    assert t.score == 1 and t.blocks[-1][1] == t.WIDEST - 30 and len(t.bits) == 1
    for _ in range(3):
        t.x = t.blocks[-1][0] + 3                              # close enough counts as perfect
        t.press("up")
    assert t.score == 4 and t.blocks[-1][1] == t.WIDEST - 30 + 14 and t.speed > Tower().speed
    t.x = t.blocks[-1][0] + t.blocks[-1][1] + 1
    t.press("up")
    assert t.dead and t.score == 4


def test_whole_app_loads_every_module(qapp, monkeypatch):
    from mcc.app import MainWindow
    from mcc.core.db import Database
    w = MainWindow(Database(":memory:"))
    assert list(w.pages) == ["home", "study", "notes", "cleaner", "notch", "settings"]
    for i in w.pages:
        w.show_page(i)
        assert hasattr(w.pages[i], "body")                     # a real page, not an error label
    w.resize(1180, 780)
    assert not w.grab().isNull()
    w.start_services()
    assert w.notch is not None and w.notch.isVisible()
    w.show_page("cleaner")
    w.pin({"w": "cleaner.downloads"}, "Downloads")              # every page is full, so a new page
    assert "Pinned" in w.hint.text() and w.notch.stack.count() == 8
    w.quit()


def test_settings_change_name_and_subjects(make_page):
    from mcc.core import profile
    from mcc.modules.settings import SettingsPage
    h = make_page(HomePage)
    assert h.hello.text() == "Hi 👋"                            # no name built in
    p = make_page(SettingsPage)
    p.subjects.setText(" , ")
    p.save_me()
    assert profile.subjects(p.db) == profile.SUBJECTS
    p.name.setText("Sam")
    p.subjects.setText("Maths, Art, Maths")
    p.save_me()
    p.db.set("greeting", "Salam")
    h.refresh()
    assert profile.subjects(p.db) == ["Maths", "Art"] and h.hello.text() == "Salam, Sam 👋"


def test_streak_rules(db):
    for d in (23, 24, 25, 26, 28, 29):          # Fri 27 Nov 2026 is off
        db.mark_active("gym", date(2026, 11, d))
    assert db.streak("gym", date(2026, 11, 30), lambda d: d.weekday() == 4) == 6
    assert db.streak("gym", date(2026, 11, 30)) == 2
    assert db.streak("gym", date(2026, 12, 2)) == 0
    assert db.streak("none") == 0
