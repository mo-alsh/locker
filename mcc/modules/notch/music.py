"""The Music page of the notch: what is playing, play and pause, skip, jump back or ahead, and volume."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

from ...core import icons, media, ui
from ...core import tiles as tilekit
from ...core.tiles import btn, ibtn, set_ibtn, text

COVER = 84


class Slider(QSlider):
    """A thin slider that leaves the mouse wheel to the notch, so scrolling still changes pages."""

    def __init__(self, maximum):
        super().__init__(Qt.Horizontal)
        self.setRange(0, maximum)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(f"""
            QSlider::groove:horizontal {{ height: 4px; background: {ui.RING_BG}; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: {ui.ACCENT}; border-radius: 2px; }}
            QSlider::handle:horizontal {{ width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; background: {ui.TEXT}; }}
            QSlider::groove:horizontal:disabled {{ background: {ui.RING_BG}; }}
            QSlider::sub-page:horizontal:disabled {{ background: {ui.MUTED}; }}
            QSlider::handle:horizontal:disabled {{ background: transparent; }}""")

    def wheelEvent(self, e):
        e.ignore()

    def mousePressEvent(self, e):                    # jump to where you click, like a music app
        if e.button() == Qt.LeftButton and self.isEnabled() and self.width() > 0:
            self.setValue(self.minimum() + round((self.maximum() - self.minimum()) * e.position().x() / self.width()))
        super().mousePressEvent(e)


class Elided(QLabel):
    """One line of text that ends in … when it is too long."""

    def __init__(self, size, color=None, bold=False):
        super().__init__()
        self.full = ""
        self.setStyleSheet(f"font-size:{size}px;" + (f"color:{color};" if color else "") + ("font-weight:600;" if bold else ""))
        self.setMinimumWidth(10)

    def set(self, t):
        self.full = t
        self.setToolTip(t)
        self._draw()

    def resizeEvent(self, e):
        self._draw()
        super().resizeEvent(e)

    def _draw(self):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.ElideRight, max(10, self.width())))


class Panel(QWidget):
    def paintEvent(self, e):
        tilekit.paint_panel(self, ui.TILE, ui.TILE_LINE)


def rounded(pix, size, radius=12):
    out = QPixmap(size * 2, size * 2)
    out.setDevicePixelRatio(2)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(0, 0, size, size, radius, radius)
    p.setClipPath(path)
    scaled = pix.scaled(size * 2, size * 2, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(2)
    p.drawPixmap(round((size - scaled.width() / 2) / 2), round((size - scaled.height() / 2) / 2), scaled)
    p.end()
    return out


class MusicPanel(QWidget):
    """Works with any app that shows up in Windows' own media controls: Spotify, YouTube in a browser,
    Media Player and more."""

    def __init__(self, notch):
        super().__init__()
        self.notch, self.db = notch, notch.db
        self.player = media.player()
        self.state, self.cover_key, self.seeking_to = None, None, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        box = Panel()
        b = QVBoxLayout(box)
        b.setContentsMargins(16, 14, 16, 12)
        b.setSpacing(8)
        v.addWidget(box)

        self.cover = QLabel()
        self.cover.setFixedSize(COVER, COVER)
        self.cover.setAlignment(Qt.AlignCenter)
        self.title = Elided(18, bold=True)
        self.artist = Elided(13, ui.MUTED)
        self.app_line = Elided(11, ui.MUTED)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addStretch()
        for w in (self.title, self.artist, self.app_line):
            words.addWidget(w)
        words.addStretch()
        top = QHBoxLayout()
        top.setSpacing(14)
        top.addWidget(self.cover)
        top.addLayout(words, 1)
        b.addLayout(top)

        self.pos_l, self.len_l = text("0:00", 11, ui.MUTED), text("0:00", 11, ui.MUTED)
        self.seek = Slider(1000)
        self.seek.sliderReleased.connect(self.seek_released)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(self.pos_l)
        bar.addWidget(self.seek, 1)
        bar.addWidget(self.len_l)
        b.addLayout(bar)

        self.back_b = btn(f"−{media.SKIP}s", lambda: self.player.do("seek", -media.SKIP))
        self.prev_b = ibtn("@previous", lambda: self.player.do("previous"), "Previous", size=34)
        self.play_b = ibtn("@play", lambda: self.player.do("toggle"), "Play", main=True, size=44)
        self.next_b = ibtn("@next", lambda: self.player.do("next"), "Next", size=34)
        self.fwd_b = btn(f"+{media.SKIP}s", lambda: self.player.do("seek", media.SKIP))
        round_style = ("QPushButton {{ background: {bg}; color: {fg}; border: none; border-radius: {r}px; padding: 0; "
                       "min-width: {d}px; max-width: {d}px; min-height: {d}px; max-height: {d}px; }}"
                       "QPushButton:hover {{ background: {hover}; }}")
        self.play_b.setStyleSheet(round_style.format(bg=ui.LIME, fg="#111", r=22, d=44, hover="#e4ff6e"))
        for w in (self.prev_b, self.next_b):
            w.setStyleSheet(round_style.format(bg=ui.TILE_LINE, fg=ui.TEXT, r=17, d=34, hover=ui.TILE_EDGE))
        self.back_b.setToolTip(f"Go back {media.SKIP} seconds")
        self.fwd_b.setToolTip(f"Skip ahead {media.SKIP} seconds")

        self.mute_b = ibtn("@volume", self.toggle_mute, "Mute")
        self.vol = Slider(100)
        self.vol.setFixedWidth(120)
        self.vol.valueChanged.connect(self.volume_moved)
        self.vol_l = text("", 11, ui.MUTED)
        self.vol_l.setFixedWidth(34)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        for w in (self.back_b, self.prev_b, self.play_b, self.next_b, self.fwd_b):
            controls.addWidget(w, 0, Qt.AlignVCenter)
        controls.addStretch()
        for w in (self.mute_b, self.vol, self.vol_l):
            controls.addWidget(w, 0, Qt.AlignVCenter)
        b.addLayout(controls)

        self.timer = QTimer(self)                        # only asks Windows while this page is showing
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.player.changed.connect(self.show_state)
        self.show_state(self.player.state)
        self.show_volume()

    def wanted_height(self):
        return max(2 * self.notch.tile_h + 24, 196)

    def showEvent(self, e):
        self.tick()
        self.timer.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def tick(self):
        self.player.poll()
        self.show_volume()

    # -- what is playing ----------------------------------------------------
    def show_state(self, s):
        self.state = s
        if not s or not (s["title"] or s["artist"]):
            self.title.set("Nothing playing")
            self.artist.set("Play music or a video in any app, like Spotify or YouTube.")
            self.app_line.set("The buttons still send play, pause and skip to your PC.")
            self.set_cover(None, None)
            self.seek.setEnabled(False)
            self.seek.setValue(0)
            self.pos_l.setText("0:00")
            self.len_l.setText("0:00")
            for w in (self.back_b, self.fwd_b):
                w.setEnabled(False)
            set_ibtn(self.play_b, "@pause" if s and s["playing"] else "@play", "Pause" if s and s["playing"] else "Play")
            return
        self.title.set(s["title"] or "Unknown title")
        self.artist.set(" · ".join(x for x in (s["artist"], s["album"]) if x) or " ")
        self.app_line.set(("Playing in " if s["playing"] else "Paused in ") + (s["app"] or "an app"))
        self.set_cover(s["cover"], s["key"])
        set_ibtn(self.play_b, "@pause" if s["playing"] else "@play", "Pause" if s["playing"] else "Play")
        for w in (self.back_b, self.fwd_b):
            w.setEnabled(s["can_seek"])
        self.seek.setEnabled(s["can_seek"])
        if s["length"]:
            self.len_l.setText(media.clock(s["length"]))
            if not self.seek.isSliderDown():
                self.seek.setValue(round(1000 * s["position"] / s["length"]))
                self.pos_l.setText(media.clock(s["position"]))
        else:
            self.len_l.setText("")
            self.pos_l.setText("")
            self.seek.setValue(0)

    def set_cover(self, data, key):
        if key is not None and key == self.cover_key:
            return
        self.cover_key = key
        pix = QPixmap()
        if data:
            pix.loadFromData(data)
        if pix.isNull():
            self.cover.setPixmap(QPixmap())
            self.cover.setText(icons.glyph("@music"))
            self.cover.setStyleSheet(f"background:{ui.TILE_LINE};border-radius:12px;color:{ui.MUTED};"
                                     f"font-family:'{icons.FONT}';font-size:32px;")
        else:
            self.cover.setStyleSheet("")
            self.cover.setText("")
            self.cover.setPixmap(rounded(pix, COVER))

    def seek_released(self):
        s = self.state
        if s and s["length"]:
            target = self.seek.value() / 1000 * s["length"]
            self.pos_l.setText(media.clock(target))
            self.player.do("seek", target - s["position"])

    # -- volume -------------------------------------------------------------
    def show_volume(self):
        pct, muted = media.volume()
        if pct is None:
            for w in (self.mute_b, self.vol, self.vol_l):
                w.setEnabled(False)
            return
        if not self.vol.isSliderDown():
            self.vol.blockSignals(True)
            self.vol.setValue(pct)
            self.vol.blockSignals(False)
        self.vol_l.setText("Muted" if muted else f"{pct}%")
        set_ibtn(self.mute_b, "@mute" if muted or pct == 0 else "@volume", "Unmute" if muted else "Mute")

    def volume_moved(self, pct):
        media.set_volume(pct)
        self.vol_l.setText(f"{pct}%")
        set_ibtn(self.mute_b, "@mute" if pct == 0 else "@volume", "Mute")

    def toggle_mute(self):
        _, muted = media.volume()
        media.set_mute(not muted)
        self.show_volume()
