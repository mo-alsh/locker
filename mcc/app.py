"""Main window, tray icon, hotkey, notch and timers."""
import logging
import sys
import traceback

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QMenu, QPushButton,
    QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from .core import hotkey, icons, paths, profile, registry, timers, ui
from .core.db import Database
from .core.paths import data_dir

SERVER = "Locker-single-instance"


def make_icon(size=64):
    """A padlock on the main colour."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 64
    p.setBrush(QColor(ui.ACCENT))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(2 * s, 2 * s, 60 * s, 60 * s), 16 * s, 16 * s)
    pen = QPen(QColor("white"), 5 * s)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(21 * s, 12 * s, 22 * s, 24 * s), 0, 180 * 16)          # the shackle
    p.drawLine(QPointF(21 * s, 24 * s), QPointF(21 * s, 29 * s))
    p.drawLine(QPointF(43 * s, 24 * s), QPointF(43 * s, 29 * s))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    p.drawRoundedRect(QRectF(15 * s, 28 * s, 34 * s, 24 * s), 6 * s, 6 * s)   # the body
    p.setBrush(QColor(ui.ACCENT))
    p.drawEllipse(QPointF(32 * s, 38 * s), 3.5 * s, 3.5 * s)                 # the keyhole
    p.drawRect(QRectF(30.5 * s, 38 * s, 3 * s, 8 * s))
    p.end()
    return QIcon(pm)


discover = registry.discover


def beep():
    try:
        import winsound
        winsound.MessageBeep(0x30)
    except Exception:
        QApplication.beep()


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.quitting, self.restart = False, False
        self.notch, self.current = None, None
        self.timers = timers.service(db)
        self.timers.done.connect(lambda t: (self.notify("Timer done", t["label"]), beep()))
        self.setWindowTitle(profile.APP_NAME)
        self.setWindowIcon(make_icon())
        self.resize(1180, 780)
        self.setMinimumSize(900, 600)

        root = QWidget()
        root.setObjectName("page")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        nav = QWidget()
        nav.setObjectName("nav")
        nav.setFixedWidth(230)
        v = QVBoxLayout(nav)
        v.setContentsMargins(14, 22, 14, 18)
        v.setSpacing(6)
        head = QLabel(f"{icons.html('@lock', 18, ui.ACCENT)}&nbsp;&nbsp;{profile.APP_NAME}")
        head.setStyleSheet("font-size:22px;font-weight:700;padding:0 6px 14px 6px;")
        v.addWidget(head)
        self.stack = QStackedWidget()
        h.addWidget(nav)
        h.addWidget(self.stack, 1)

        self.pages, self.buttons = {}, {}
        group = QButtonGroup(self)
        for m in discover():
            try:
                page = m["page"](self)
            except Exception:
                logging.exception("Page %s failed", m["id"])
                page = ui.label(f"{m['title']} could not start. See the log file in the data folder.")
            self.pages[m["id"]] = page
            self.stack.addWidget(page)
            b = QPushButton("  " + m["title"].replace("&", "&&"))
            b.setIcon(icons.qicon(m["icon"], 18, ui.MUTED))
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=0, i=m["id"]: self.show_page(i))
            group.addButton(b)
            v.addWidget(b)
            self.buttons[m["id"]] = b
        v.addStretch()
        self.pin_b = QPushButton("  Pin to notch")
        self.pin_b.setIcon(icons.qicon("@pin", 18, ui.MUTED))
        self.pin_b.setProperty("kind", "ghost")
        self.pin_b.setCursor(Qt.PointingHandCursor)
        self.pin_b.setToolTip("Add a widget or shortcut from this page to the notch at the top of your screen")
        self.pin_b.clicked.connect(self.pin_menu)
        v.addWidget(self.pin_b)
        self.hint = ui.muted()
        v.addWidget(self.hint)

        self.hotkey = hotkey.GlobalHotkey(self)
        self.hotkey.pressed.connect(self.toggle)
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip(profile.APP_NAME)
        self.tray.activated.connect(
            lambda r: self.toggle() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        menu = QMenu(self)
        for text, fn in (("Open", self.bring_up), ("Quit", self.quit)):
            a = QAction(text, self)
            a.triggered.connect(lambda _=False, f=fn: f())
            menu.addAction(a)
        self.tray.setContextMenu(menu)
        self.show_page("home" if "home" in self.pages else next(iter(self.pages)))

    def set_accent(self, color):
        """Changes the main colour of the whole app and the notch at once, and remembers it."""
        used = ui.set_accent(color, QApplication.instance())
        self.db.set("accent", used)
        icon = make_icon()
        self.setWindowIcon(icon)
        self.tray.setIcon(icon)
        if self.notch is not None:
            self.notch.reload()
        page = self.pages.get(self.current) if isinstance(self.current, str) else None
        if page is not None and hasattr(page, "refresh"):
            page.refresh()
        return used

    def set_base(self, color, save=True):
        """Changes the background colour of the whole app and the notch at once."""
        import importlib
        import pkgutil
        from . import modules
        for m in pkgutil.walk_packages(modules.__path__, modules.__name__ + "."):
            try:
                importlib.import_module(m.name)     # so styles made later are tinted too
            except Exception:
                logging.exception("Could not load %s", m.name)
        used = ui.set_base(color, QApplication.instance())
        if save:
            self.db.set("base", used)
        if self.notch is not None:
            self.notch.reload()
        for page in self.pages.values():
            if hasattr(page, "refresh") and page.isVisible():
                page.refresh()
        self.update()
        return used

    def start_services(self):
        self.tray.show()
        self.apply_hotkey()
        try:
            from .modules.notch.window import Notch
            self.notch = Notch(self)
        except Exception:
            logging.exception("The notch could not start")

    def pin_menu(self):
        """Widgets and a shortcut from the page you are on, ready to pin."""
        pid = self.current
        meta = next((m for m in discover() if m["id"] == pid), None)
        menu = QMenu(self)
        for w in registry.widgets(self.db).values():
            if w["module_id"] == pid:
                menu.addAction(icons.qicon(w["icon"], 18), f"{w['title']} (widget)", lambda w=w: self.pin({"w": w["id"]}, w["title"]))
        if meta:
            menu.addAction(icons.qicon(meta["icon"], 18), f"Shortcut: open {meta['title']}",
                           lambda: self.pin({"s": f"page.{pid}"}, f"Open {meta['title']}"))
        menu.addSeparator()
        menu.addAction("More widgets and shortcuts…", lambda: self.show_page("notch"))
        menu.exec(self.pin_b.mapToGlobal(QPoint(0, -menu.sizeHint().height())))

    def pin(self, item, name):
        from .modules.notch import logic as notch_logic
        cfg = notch_logic.config(self.db)
        i = notch_logic.add_anywhere(cfg, item)
        notch_logic.save(self.db, cfg)
        if self.notch is not None:
            self.notch.reload()
        page = self.pages.get("notch")
        if hasattr(page, "refresh"):
            page.refresh()
        self.hint.setText(f"Pinned {name} to the notch page {cfg['pages'][i]['name']}.")

    def apply_hotkey(self):
        key = self.db.get("hotkey", hotkey.DEFAULT)
        ok = self.hotkey.start(key)
        self.hint.setText(f"Open with {key}" if ok else f"{key} is taken by another app. Pick another in Settings.")
        return ok

    def show_page(self, page_id):
        if page_id not in self.pages:               # a page that was taken out of the app, such as the old gym tracker
            page_id = "home"
        page = self.pages[page_id]
        self.current = page_id
        self.stack.setCurrentWidget(page)
        self.buttons[page_id].setChecked(True)
        if hasattr(page, "refresh"):
            try:
                page.refresh()
            except Exception:
                logging.exception("Refresh of %s failed", page_id)

    def notify(self, heading, text):
        self.tray.showMessage(heading, text, make_icon(), 6000)

    def toggle(self):
        if self.isVisible() and self.isActiveWindow() and not self.isMinimized():
            self.hide()
        else:
            self.bring_up()

    def bring_up(self):
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()
        current = self.stack.currentWidget()
        if hasattr(current, "refresh"):
            current.refresh()

    def closeEvent(self, e):
        # The X button keeps the app in the tray so timers and the hotkey work.
        if self.quitting or not self.tray.isVisible():
            self.quitting = True
            for page in self.pages.values():
                if hasattr(page, "shutdown"):
                    page.shutdown()
            e.accept()
            return
        e.ignore()
        self.hide()
        if not self.db.get("tray_hint_shown", False):
            self.db.set("tray_hint_shown", True)
            self.notify("Still running", f"Right-click the {profile.APP_NAME} icon near the clock to quit.")

    def quit(self):
        self.quitting = True
        self.hotkey.stop()
        if self.notch is not None:
            self.notch.close()
        self.close()
        QApplication.quit()


def relaunch():
    """Starts Locker again, after a factory reset."""
    import subprocess
    args = [a for a in (sys.argv[1:] if paths.FROZEN else sys.argv) if a != "--hidden"]
    exe = sys.executable.replace("python.exe", "pythonw.exe") if not paths.FROZEN else sys.executable
    subprocess.Popen([exe, *args], creationflags=0x00000008 | 0x00000200, close_fds=True)   # detached, own group


def main():
    happened = paths.prepare()
    logging.basicConfig(filename=str(data_dir() / "mcc.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    sys.excepthook = lambda *a: logging.error("Crash\n%s", "".join(traceback.format_exception(*a)))
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Locker.App")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    db = Database()
    if happened == "copied":                        # your data from before the rename: keep your chapters
        db.set("setup_done", True)
        most = db.value("SELECT MAX(num) FROM chapters WHERE num>0", default=0) if db.one(
            "SELECT 1 FROM sqlite_master WHERE name='chapters'") else 0
        if most and db.get("chapters_count") is None:
            db.set("chapters_count", most)
    ui.set_accent(db.get("accent") or ui.DEFAULT_ACCENT)
    ui.apply(app)

    sock = QLocalSocket()
    sock.connectToServer(SERVER)
    if sock.waitForConnected(300):            # already running: show that window
        sock.write(b"show")
        sock.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(SERVER)
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    server.listen(SERVER)

    from .modules.settings import firstrun
    if firstrun.needed(db):
        firstrun.FirstRun(db).exec()
    win = MainWindow(db)
    server.newConnection.connect(lambda: (server.nextPendingConnection(), win.bring_up()))
    win.start_services()
    if db.get("base"):                              # your background colour, once every part has loaded
        win.set_base(db.get("base"), save=False)
    if "--hidden" not in sys.argv:
        QTimer.singleShot(0, win.bring_up)
    logging.info("Started, pages: %s%s", ", ".join(win.pages), f" ({happened})" if happened else "")
    code = app.exec()
    if win.restart:
        server.close()
        db.con.close()
        logging.info("Restarting after a factory reset")
        logging.shutdown()
        relaunch()
    return code
