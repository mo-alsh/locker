"""Shortcuts: press a key combination for you, open an app, file or website,
or jump to a Locker page. Built-in ones plus any you make."""
import ctypes
import os
import time
import uuid

MODS = ["win", "ctrl", "shift", "alt"]           # the order Windows writes them in
KEYUP, EXTENDED = 0x2, 0x1

VK = {
    "ctrl": 0xA2, "shift": 0xA0, "alt": 0xA4, "win": 0x5B,
    "space": 0x20, "enter": 0x0D, "tab": 0x09, "esc": 0x1B, "backspace": 0x08, "delete": 0x2E,
    "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "printscreen": 0x2C, "menu": 0x5D,
    "capslock": 0x14, ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF,
    "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE,
    "mute": 0xAD, "volumedown": 0xAE, "volumeup": 0xAF, "nexttrack": 0xB0, "prevtrack": 0xB1, "playpause": 0xB3,
}
VK.update({chr(c).lower(): c for c in range(0x41, 0x5B)})
VK.update({str(n): 0x30 + n for n in range(10)})
VK.update({f"f{n}": 0x6F + n for n in range(1, 25)})
# Keys that Windows expects with the "extended" flag.
EXTENDED_KEYS = {"win", "delete", "insert", "home", "end", "pageup", "pagedown", "left", "up", "right", "down",
                 "printscreen", "menu", "mute", "volumedown", "volumeup", "nexttrack", "prevtrack", "playpause"}
# Left/right versions of a key, as a recorded key press reports them.
FROM_VK = {vk: name for name, vk in VK.items()}
FROM_VK.update({0x10: "shift", 0xA1: "shift", 0x11: "ctrl", 0xA3: "ctrl", 0x12: "alt", 0xA5: "alt", 0x5C: "win"})

NAMES = {"ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "win": "Win", "esc": "Esc", "pageup": "Page Up",
         "pagedown": "Page Down", "printscreen": "Print Screen", "capslock": "Caps Lock", "volumeup": "Volume up",
         "volumedown": "Volume down", "nexttrack": "Next track", "prevtrack": "Previous track",
         "playpause": "Play/Pause", "menu": "Menu"}
ALIASES = {"control": "ctrl", "windows": "win", "meta": "win", "super": "win", "escape": "esc", "return": "enter",
           "del": "delete", "ins": "insert", "pgup": "pageup", "pgdn": "pagedown", "prtsc": "printscreen",
           "plus": "=", "minus": "-", "period": ".", "comma": ",", "spacebar": "space"}

KINDS = {"keys": "Press keys", "open": "Open an app, file or website", "page": "Open a Locker page"}

PRESETS = [
    ("snip", "Snip screen", "@snip", "keys", ["win", "shift", "s"]),
    ("snipsave", "Snip & save", "@camera", "snipsave", None),
    ("snipsfolder", "Snips folder", "@photo", "snipsfolder", None),
    ("textgrab", "Text extractor", "@text", "textgrab", None),
    ("copy", "Copy", "@copy", "keys", ["ctrl", "c"]),
    ("paste", "Paste", "@paste", "keys", ["ctrl", "v"]),
    ("cut", "Cut", "@cut", "keys", ["ctrl", "x"]),
    ("undo", "Undo", "@undo", "keys", ["ctrl", "z"]),
    ("redo", "Redo", "@redo", "keys", ["ctrl", "y"]),
    ("selectall", "Select all", "@selectall", "keys", ["ctrl", "a"]),
    ("save", "Save", "@save", "keys", ["ctrl", "s"]),
    ("clipboard", "Clipboard history", "@clipboard", "keys", ["win", "v"]),
    ("emoji", "Emoji", "@emoji", "keys", ["win", "."]),
    ("desktop", "Show desktop", "@desktop", "keys", ["win", "d"]),
    ("explorer", "File Explorer", "@explorer", "keys", ["win", "e"]),
    ("winsettings", "Windows Settings", "@settings", "keys", ["win", "i"]),
    ("taskview", "Task view", "@taskview", "keys", ["win", "tab"]),
    ("taskmgr", "Task Manager", "@chart", "keys", ["ctrl", "shift", "esc"]),
    ("screenshot", "Screenshot to file", "@fullscreen", "keys", ["win", "printscreen"]),
    ("start", "Start menu", "@windows", "keys", ["win"]),
    ("screenrecord", "Screen record", "@video", "keys", ["win", "alt", "r"]),
    ("record30", "Record last 30 seconds", "@history", "keys", ["win", "alt", "g"]),
    ("reopentab", "Reopen closed tab", "@refresh", "keys", ["ctrl", "shift", "t"]),
    ("quicksettings", "Quick settings", "@wifi", "keys", ["win", "a"]),
    ("snapleft", "Snap window left", "@left", "keys", ["win", "left"]),
    ("snapright", "Snap window right", "@right", "keys", ["win", "right"]),
    ("volup", "Volume up", "@volumeup", "keys", ["volumeup"]),
    ("voldown", "Volume down", "@volumedown", "keys", ["volumedown"]),
    ("mute", "Mute", "@mute", "keys", ["mute"]),
    ("play", "Play / pause", "@play", "keys", ["playpause"]),
    ("lock", "Lock PC", "@lock", "lock", None),
    ("snippingtool", "Snipping Tool", "@crop", "open", "SnippingTool.exe"),
    ("claude", "Claude", "@chat", "open", r"shell:AppsFolder\AnthropicPBC.Claude_fnn82j28hfe8t!Claude"),
    ("calc", "Calculator", "@calculator", "open", "calc.exe"),
    ("notepad", "Notepad", "@note", "open", "notepad.exe"),
]

CUSTOM = "shortcuts_custom"


def key_label(k):
    return NAMES.get(k, k.upper() if len(k) == 1 else k.capitalize())


def keys_text(keys):
    return " + ".join(key_label(k) for k in keys)


def check_keys(keys):
    """Clean list in the usual order (modifiers first). Raises ValueError."""
    keys = [ALIASES.get(k.strip().lower(), k.strip().lower()) for k in keys if k.strip()]
    bad = [k for k in keys if k not in VK]
    if bad:
        raise ValueError(f"Unknown key: {bad[0]}")
    main = list(dict.fromkeys(k for k in keys if k not in MODS))
    if len(main) > 1:
        raise ValueError("Use one main key, plus any of Ctrl, Shift, Alt and Win")
    out = [m for m in MODS if m in keys] + main
    if not main and out != ["win"]:
        raise ValueError("Add a main key, such as C or F5")
    return out


def parse(text):
    """'Ctrl + Shift + S' -> ['ctrl', 'shift', 's']."""
    return check_keys([p for p in text.replace(" ", "").split("+") if p])


def events(keys):
    """The key presses and releases, as (virtual key, flags)."""
    down = [(VK[k], EXTENDED if k in EXTENDED_KEYS else 0) for k in check_keys(keys)]
    return down + [(vk, f | KEYUP) for vk, f in reversed(down)]


def send(keys):
    user32 = ctypes.windll.user32
    for vk, flags in events(keys):
        user32.keybd_event(vk, 0, flags, 0)
        time.sleep(0.01)


# -- the library ---------------------------------------------------------
def _preset(sid, name, icon, kind, value):
    sc = {"id": sid, "name": name, "icon": icon, "kind": kind, "builtin": True}
    sc["keys" if kind == "keys" else "target"] = value
    return sc


def page_shortcuts():
    from . import registry
    return [{"id": f"page.{m['id']}", "name": f"Open {m['title']}", "icon": m["icon"], "kind": "page",
             "target": m["id"], "builtin": True} for m in registry.discover()]


LABELS = "item_labels"          # your own names and symbols for built-in shortcuts and widgets


def labels(db):
    return db.get(LABELS, {})


def relabel(db, key, name, icon, default_name, default_icon):
    """Give a built-in item ("s:copy", "w:clock") your own name and symbol.
    Blank or unchanged values go back to the default. Raises ValueError."""
    from . import icons
    name, icon = " ".join(name.split()), icons.clean(icon, "")
    if len(name) > 30:
        raise ValueError("Keep the name under 30 letters")
    mine = {}
    if name and name != default_name:
        mine["name"] = name
    if icon and icon != default_icon:
        mine["icon"] = icon
    all_labels = labels(db)
    if mine:
        all_labels[key] = mine
    else:
        all_labels.pop(key, None)
    db.set(LABELS, all_labels)


def apply_label(item, mine, name_key="name"):
    """A copy of item with your name and symbol, remembering the defaults."""
    out = {**item, f"default_{name_key}": item[name_key], "default_icon": item["icon"]}
    if mine:
        out[name_key] = mine.get("name", item[name_key])
        out["icon"] = mine.get("icon", item["icon"])
    return out


def all_shortcuts(db):
    """{id: shortcut}: built-in, then one per Locker page, then yours."""
    mine = labels(db)
    out = {p[0]: _preset(*p) for p in PRESETS}
    out.update({s["id"]: s for s in page_shortcuts()})
    out = {sid: apply_label(s, mine.get(f"s:{sid}")) for sid, s in out.items()}
    out.update({s["id"]: {**s, "builtin": False} for s in db.get(CUSTOM, [])})
    return out


def describe(sc):
    if sc["kind"] == "keys":
        return keys_text(sc["keys"])
    if sc["kind"] == "lock":
        return "Locks the PC"
    if sc["kind"] == "snipsave":
        return "Snips like Win + Shift + S, then saves the snip to Pictures\\Snips"
    if sc["kind"] == "snipsfolder":
        return "Opens Pictures\\Snips, where Snip & save puts your snips"
    if sc["kind"] == "textgrab":
        return "Snip part of the screen and copy the words in it"
    if sc["kind"] == "page":
        return "Opens this page in Locker"
    return sc["target"]


def save_custom(db, name, icon, kind, value, sid=None):
    """Add or change one of your shortcuts. Returns its id. Raises ValueError."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Give the shortcut a name")
    if len(name) > 30:
        raise ValueError("Keep the name under 30 letters")
    from . import icons
    sc = {"id": sid or "c" + uuid.uuid4().hex[:8], "name": name, "icon": icons.clean(icon), "kind": kind}
    if kind == "keys":
        sc["keys"] = check_keys(value)
    elif kind == "open":
        value = value.strip().strip('"')
        if not value:
            raise ValueError("Type what to open: a website, or pick a file or app with Browse")
        sc["target"] = value
    elif kind == "page":
        if value not in {s["target"] for s in page_shortcuts()}:
            raise ValueError("Pick a page")
        sc["target"] = value
    else:
        raise ValueError("Pick what the shortcut does")
    items = db.get(CUSTOM, [])
    if sid:
        if not any(s["id"] == sid for s in items):
            raise ValueError("That shortcut no longer exists")
        items = [sc if s["id"] == sid else s for s in items]
    else:
        items.append(sc)
    db.set(CUSTOM, items)
    return sc["id"]


def rename_custom(db, sid, name, icon):
    """Change just the name and symbol of one of your shortcuts. Raises ValueError."""
    sc = next((s for s in db.get(CUSTOM, []) if s["id"] == sid), None)
    if sc is None:
        raise ValueError("That shortcut no longer exists")
    save_custom(db, name, icon, sc["kind"], sc.get("keys") or sc.get("target"), sid)


def delete_custom(db, sid):
    db.set(CUSTOM, [s for s in db.get(CUSTOM, []) if s["id"] != sid])


PROGRAMS = (".exe", ".lnk", ".bat", ".cmd", ".msc", ".url")


def resolve(target):
    """'youtube.com' becomes a web address. Files, apps and links stay as they are."""
    if ":" in target or "\\" in target or os.path.exists(target):
        return target
    if "." in target and not target.lower().endswith(PROGRAMS) and " " not in target:
        return "https://" + target
    return target


def run(sc, app=None):
    """Do what the shortcut says. Raises OSError if Windows cannot open it."""
    kind = sc["kind"]
    if kind == "keys":
        send(sc["keys"])
    elif kind == "open":
        os.startfile(resolve(sc["target"]))
    elif kind == "page" and app is not None:
        app.show_page(sc["target"])
        app.bring_up()
    elif kind == "lock":
        ctypes.windll.user32.LockWorkStation()
    elif kind == "snipsave":
        from . import snips
        snips.saver().start()
        send(["win", "shift", "s"])
    elif kind == "snipsfolder":
        from . import snips
        snips.open_folder()
    elif kind == "textgrab":
        from . import textgrab
        textgrab.grabber().start()
        send(["win", "shift", "s"])
