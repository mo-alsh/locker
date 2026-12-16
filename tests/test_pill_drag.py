"""The handle on the pill: resting on it never opens the notch, and dragging it moves the pill sideways."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest


def test_drag_handle_moves_the_pill_and_never_opens_it(qapp, db):
    from mcc.modules.notch import logic, window
    n = window.Notch(type("A", (), {"db": db, "notify": lambda *a: None})())
    try:
        n.place(animate=False)
        n.show()
        scr = QGuiApplication.primaryScreen().geometry()
        r = n.geometry()
        assert abs(r.center().x() - scr.center().x()) <= 1                    # starts in the middle
        g = n.grip.geometry()
        assert g.right() < r.width() and g.left() > r.width() // 2             # on the right of the pill
        assert n.pill.geometry().right() < g.right()

        QTest.mousePress(n.grip, Qt.LeftButton, pos=QPoint(5, 5))
        QTest.mouseMove(n.grip, QPoint(5 + 150, 5))
        QTest.mouseRelease(n.grip, Qt.LeftButton, pos=QPoint(5 + 150, 5))
        assert n.cfg["x_offset"] == 150 and logic.config(db)["x_offset"] == 150   # saved
        assert n.geometry().center().x() - scr.center().x() in (149, 150, 151)
        assert n.geometry().y() == r.y() and not n.expanded                   # sideways only, still closed

        n.cfg["x_offset"] = n.clamp_offset(10 ** 6)                            # can't leave the screen
        n.place(animate=False)
        assert n.geometry().right() <= scr.right()

        n.grip.enterEvent(None)                                                # resting on the handle
        assert not n.hover.isActive()
        n.expand()
        assert n.geometry().center().x() > scr.center().x()                   # opens under where the pill is
        assert not n.grip.isVisible()
    finally:
        n.close()
