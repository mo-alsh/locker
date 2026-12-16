from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox, QColorDialog, QComboBox, QLineEdit, QPushButton

from ...core import autostart, hotkey, paths, profile, ui
from ...core.paths import data_dir


class SettingsPage(ui.Page):
    heading = "Settings"

    def build(self):
        self.name = QLineEdit(profile.name(self.db))
        self.subjects = QLineEdit(", ".join(profile.subjects(self.db)))
        self.me_msg = ui.muted()
        self.body.addWidget(ui.card(ui.muted("Name"), self.name, ui.muted("Courses or disciplines, separated by commas"), self.subjects,
                                    ui.row(ui.button("Save", self.save_me, "primary"), self.me_msg), heading="About me"))
        self.auto = QCheckBox("Start with my PC (opens quietly in the tray)")
        self.auto.clicked.connect(self.set_auto)
        self.body.addWidget(ui.card(self.auto, heading="Startup"))

        self.swatches = []
        for name, color in ui.SWATCHES:
            b = QPushButton()
            b.setFixedSize(34, 34)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(name)
            b.color = color
            b.clicked.connect(lambda _=False, c=color: self.set_color(c))
            self.swatches.append(b)
        self.bases = []
        for name, shown, value in ui.BASES:
            b = QPushButton()
            b.setFixedSize(34, 34)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(name)
            b.color, b.value = shown, value
            b.clicked.connect(lambda _=False, v=value: self.set_base(v))
            self.bases.append(b)
        self.custom_base = ui.button("Pick any colour", self.pick_base)
        self.base_msg = ui.muted()
        self.custom = ui.button("Pick any colour", self.pick_color)
        self.reset_color = ui.button("Reset", lambda: self.set_color(ui.DEFAULT_ACCENT), "ghost")
        self.color_msg = ui.muted()
        self.body.addWidget(ui.card(
            ui.muted("Used for buttons, selected items, sliders and the notch outline. Lime stays for things that are running."),
            ui.row(*self.swatches), ui.row(self.custom, self.reset_color, self.color_msg),
            ui.label("Background", 15, bold=True),
            ui.muted("Tints every background, panel, tile and the notch. Light and dark stay the same, so text stays easy to read."),
            ui.row(*self.bases), ui.row(self.custom_base, ui.button("Reset", lambda: self.set_base(ui.DEFAULT_BASE), "ghost"),
                                        self.base_msg), heading="Theme colours"))
        self.draw_swatches()

        self.keys = QComboBox()
        self.keys.addItems(hotkey.CHOICES)
        self.keys.setCurrentText(self.db.get("hotkey", hotkey.DEFAULT))
        self.keys.activated.connect(self.set_key)
        self.key_msg = ui.muted()
        self.body.addWidget(ui.card(ui.row(self.keys), self.key_msg, heading="Global hotkey"))
        self.body.addWidget(ui.card(
            ui.muted(f"Everything is saved on this PC only, in {data_dir()}. Copy that folder to back up."),
            ui.row(ui.button("Quit the app fully", self.app.quit), ui.button("Factory reset…", self.factory_reset)),
            ui.muted("Factory reset starts Locker fresh, as if it was just installed: no name, subjects, study time, "
                     "lists, notes or settings. Nothing is deleted. Your data is moved into a backup folder first."),
            heading="Data"))

    def refresh(self):
        self.auto.setChecked(autostart.is_enabled())
        self.draw_swatches()

    def draw_swatches(self):
        for b in self.swatches:
            on = b.color.lower() == ui.ACCENT.lower()
            b.setStyleSheet(f"QPushButton {{ background: {b.color.upper()}; border-radius: 17px; padding: 0; min-height: 0;"
                            f" border: {'3px solid #ffffff' if on else '2px solid transparent'}; }}"
                            f"QPushButton:hover {{ border: 3px solid #ffffff; }}")
        for b in self.bases:
            on = b.value.lower() == ui.BASE.lower()
            b.setStyleSheet(f"QPushButton {{ background: {b.color.upper()}; border-radius: 17px; padding: 0; min-height: 0;"
                            f" border: {'3px solid #FFFFFF' if on else '2px solid transparent'}; }}"
                            f"QPushButton:hover {{ border: 3px solid #FFFFFF; }}")
        if not any(b.value.lower() == ui.BASE.lower() for b in self.bases):
            self.base_msg.setText("Your own colour")
        if not any(b.color.lower() == ui.ACCENT.lower() for b in self.swatches):
            self.color_msg.setText(f"Your colour: {ui.ACCENT}")

    def pick_base(self):
        c = QColorDialog.getColor(QColor(ui.BASE if ui.BASE != ui.DEFAULT_BASE else "#7c5cd6"), self, "Pick the background colour")
        if c.isValid():
            self.set_base(c.name())

    def set_base(self, color):
        if hasattr(self.app, "set_base"):
            self.app.set_base(color)
        else:
            ui.set_base(color)
        self.base_msg.setText("")
        self.draw_swatches()

    def pick_color(self):
        c = QColorDialog.getColor(QColor(ui.ACCENT), self, "Pick the main colour")
        if c.isValid():
            self.set_color(c.name())

    def set_color(self, color):
        used = self.app.set_accent(color) if hasattr(self.app, "set_accent") else ui.set_accent(color)
        self.color_msg.setText("" if used == color.lower() else "Made a little lighter so it shows on the dark theme.")
        self.draw_swatches()

    def save_me(self):
        subjects = list(dict.fromkeys(s.strip() for s in self.subjects.text().split(",") if s.strip()))
        if not (self.name.text().strip() and subjects):
            self.me_msg.setText("Enter a name and at least one subject.")
            return
        self.db.set("name", self.name.text().strip())
        self.db.set("subjects", subjects)
        self.me_msg.setText("Saved. Subject lists update the next time the app starts.")

    def factory_reset(self):
        if not ui.confirm(self, "Factory reset",
                          f"Start {profile.APP_NAME} fresh, with none of your data?\n\n"
                          f"{profile.APP_NAME} closes, moves everything in {data_dir()} into a backup folder next to it, "
                          f"and opens again like new. To get your data back later, quit {profile.APP_NAME} and move that "
                          "backup folder back. Running timers stop.", "Reset and restart"):
            return
        paths.ask_factory_reset()
        self.app.restart = True
        self.app.quit()

    def set_auto(self, on):
        try:
            autostart.set_enabled(on)
        except OSError as e:
            ui.tell(self, "Could not change startup", str(e))
        self.refresh()

    def set_key(self):
        self.db.set("hotkey", self.keys.currentText())
        ok = self.app.apply_hotkey()
        self.key_msg.setText("Hotkey saved." if ok else "Another app already uses that one. Please pick a different one.")


MODULE = {"id": "settings", "title": "Settings", "icon": "@settings", "order": 90, "page": SettingsPage}
