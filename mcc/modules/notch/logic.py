"""Notch layout: pages of widgets and shortcuts, saved as one setting.

Each page is a grid 4 spaces wide and 3 rows tall. A widget takes 2 spaces,
a shortcut takes 1. Items are placed in order, left to right.
"""
import copy

COLS, ROWS = 4, 3
SIZE_MIN, SIZE_MAX = 85, 150                     # percent, set with the slider
OLD_SIZES = {"Small": 85, "Medium": 100, "Large": 120}
OPEN_ON = ["Hover", "Click"]


PILL_MIN, PILL_MAX = 70, 200                     # percent, the small notch's own slider
OPACITY_MIN, OPACITY_MAX = 20, 100               # percent; 100 is solid
STYLES = ["Attached to the top", "Floating"]      # floating is a rounded island with a gap above it
KINDS = {"apps": "Apps", "lists": "Lists"}        # pages that show something of their own, not a grid
APP_DUPES = {"explorer", "winsettings", "calc", "notepad", "claude"}   # these live on the Apps page now
VERSION = 4
GONE = ("gym.", "arabic.")                        # widgets and shortcuts from parts taken out of the app
GONE_SHORTCUTS = {"page.gym", "page.arabic"}
PC = [{"w": f"pc.{k}"} for k in ("cpu", "gpu", "ram", "net", "disk", "power")]
SPARE_SHORTCUTS = [{"s": s} for s in ("taskview", "start", "mute", "play", "cut", "snipsfolder", "screenshot",
                                      "volup", "voldown", "emoji", "desktop")]


def dims(size):
    """(open width, tile height) for the open notch, size in percent."""
    s = max(SIZE_MIN, min(SIZE_MAX, size)) / 100
    return round(640 * s), max(96, round(100 * s))


def pill_dims(size):
    """(height, font size, side padding) for the small notch, size in percent."""
    s = max(PILL_MIN, min(PILL_MAX, size)) / 100
    return round(30 * s), max(9, round(13 * s)), round(20 * s)
MAX_PAGES = 9
KEY = "notch"

DEFAULT = {
    "enabled": True, "size": 100, "pill_size": 100, "opacity": 97, "show_pill": True, "labels": False, "open_on": "Hover", "hide_fullscreen": True,
    "style": STYLES[0], "v": VERSION,
    "pill": {"clock": True, "study": True, "timers": True, "stats": True},
    "pages": [
        {"name": "Main", "items": [{"w": "clock"}, {"w": "study.session"}, {"w": "timers"}, {"w": "study.deadline"},
                                   {"s": "snip"}, {"s": "copy"}, {"s": "paste"}, {"s": "clipboard"}]},
        {"name": "Apps", "kind": "apps", "items": []},
        {"name": "Shortcuts", "items": [{"s": s} for s in ("snippingtool", "taskmgr", "desktop", "emoji", "lock", "screenshot",
                                                           "undo", "redo", "selectall", "save", "volup", "voldown")]},
        {"name": "Lists", "kind": "lists", "items": []},
        {"name": "Today", "items": [{"w": "study.today"}, {"w": "home.streaks"}, {"w": "study.pomodoro"}, {"w": "home.quote"},
                                    {"w": "pc.net"}, {"w": "pc.power"}]},
        {"name": "PC", "items": [{"w": "pc.cpu"}, {"w": "pc.gpu"}, {"w": "pc.ram"}, {"w": "pc.disk"},
                                 {"s": "taskview"}, {"s": "start"}, {"s": "mute"}, {"s": "play"}]},
    ],
}


def config(db):
    cfg = copy.deepcopy(DEFAULT)
    saved = db.get(KEY) or {}
    cfg.update({k: copy.deepcopy(v) for k, v in saved.items() if k in DEFAULT})
    cfg["pill"] = {**DEFAULT["pill"], **saved.get("pill", {})}
    if "size" not in saved and saved.get("width") in OLD_SIZES:     # from the Small/Medium/Large version
        cfg["size"] = OLD_SIZES[saved["width"]]
    cfg["size"] = max(SIZE_MIN, min(SIZE_MAX, int(cfg["size"])))
    cfg["pill_size"] = max(PILL_MIN, min(PILL_MAX, int(cfg["pill_size"])))
    cfg["opacity"] = max(OPACITY_MIN, min(OPACITY_MAX, int(cfg["opacity"])))
    if cfg["style"] not in STYLES:
        cfg["style"] = STYLES[0]
    if not cfg["pages"]:
        cfg["pages"] = copy.deepcopy(DEFAULT["pages"][:1])
    if saved and int(saved.get("v", 1)) < VERSION:
        upgrade(cfg, int(saved.get("v", 1)))
        db.set(KEY, cfg)
    return cfg


def upgrade(cfg, old=1):
    """Brings an older saved layout up to date, one version at a time."""
    if old < 2:
        add_special_pages(cfg)
    if old < 4:                                  # the gym tracker and Arabic Corner were taken out
        for p in cfg["pages"]:
            p["items"] = [i for i in p["items"] if not str(i.get("w", "")).startswith(GONE)
                          and i.get("s") not in GONE_SHORTCUTS]
        fill_spaces(cfg)
    cfg["v"] = VERSION


def fill_spaces(cfg):
    """Fills the empty spaces on your grid pages: PC widgets first, then handy shortcuts,
    never one that is already on the notch. PC widgets that do not fit get a PC page of their own."""
    used = [i for p in cfg["pages"] for i in p["items"]]
    widgets = [w for w in PC if w not in used]
    spare = [s for s in SPARE_SHORTCUTS if s not in used]
    for p in cfg["pages"]:
        if kind(p):
            continue
        for w in list(widgets):
            if fits(p["items"] + [w]):
                p["items"].append(w)
                widgets.remove(w)
        for s in list(spare):
            if fits(p["items"] + [s]):
                p["items"].append(s)
                spare.remove(s)
    if widgets and len(cfg["pages"]) < MAX_PAGES:
        page = {"name": "PC", "items": []}
        for item in widgets + spare:
            if fits(page["items"] + [item]):
                page["items"].append(item)
        cfg["pages"].append(page)


def add_special_pages(cfg):
    """From before the Apps and Lists pages: add them once, and take apps off the other pages."""
    for p in cfg["pages"]:
        if not p.get("kind"):
            p["items"] = [i for i in p["items"] if i.get("s") not in APP_DUPES]
    kinds = {p.get("kind") for p in cfg["pages"]}
    if "apps" not in kinds:
        cfg["pages"].insert(min(1, len(cfg["pages"])), {"name": "Apps", "kind": "apps", "items": []})
    if "lists" not in kinds:
        cfg["pages"].insert(min(3, len(cfg["pages"])), {"name": "Lists", "kind": "lists", "items": []})
    del cfg["pages"][MAX_PAGES:]


def kind(page):
    return page.get("kind") if page.get("kind") in KINDS else None


def floating(cfg):
    return cfg.get("style") == STYLES[1]


def save(db, cfg):
    db.set(KEY, cfg)


def span(item):
    return 2 if "w" in item else 1


def place(items):
    """([(item, row, col, span)], [items that do not fit])."""
    out, over, r, c = [], [], 0, 0
    for it in items:
        s = span(it)
        if c + s > COLS:
            r, c = r + 1, 0
        if r >= ROWS:
            over.append(it)
            continue
        out.append((it, r, c, s))
        c += s
        if c >= COLS:
            r, c = r + 1, 0
    return out, over


def fits(items):
    return not place(items)[1]


def rows_used(items):
    placed = place(items)[0]
    return max((r for _, r, _, _ in placed), default=0) + 1


def spaces_used(items):
    return sum(span(i) for i in items)


def _page(cfg, i):
    if not 0 <= i < len(cfg["pages"]):
        raise ValueError("That page no longer exists")
    return cfg["pages"][i]


def add(cfg, page, item):
    p = _page(cfg, page)
    if kind(p):
        raise ValueError(f"{p['name']} shows your {KINDS[kind(p)].lower()}. Add widgets and shortcuts to another page")
    if item in p["items"]:
        raise ValueError(f"It is already on {p['name']}")
    if not fits(p["items"] + [item]):
        raise ValueError(f"{p['name']} is full. Remove something, or add a new page")
    p["items"].append(item)


def add_anywhere(cfg, item, prefer=0):
    """Adds to the preferred page, else the first with room, else a new page.
    Returns the page number used."""
    order = [prefer] + [i for i in range(len(cfg["pages"])) if i != prefer]
    for i in order:
        if 0 <= i < len(cfg["pages"]) and not kind(cfg["pages"][i]):
            p = cfg["pages"][i]
            if item in p["items"]:
                return i
            if fits(p["items"] + [item]):
                p["items"].append(item)
                return i
    add_page(cfg, "")
    cfg["pages"][-1]["items"].append(item)
    return len(cfg["pages"]) - 1


def remove(cfg, page, i):
    items = _page(cfg, page)["items"]
    if 0 <= i < len(items):
        items.pop(i)


def move(cfg, page, i, delta):
    """Moves one item earlier or later. Returns its new position."""
    items = _page(cfg, page)["items"]
    j = i + delta
    if not (0 <= i < len(items) and 0 <= j < len(items)):
        return i
    trial = items[:]
    trial[i], trial[j] = trial[j], trial[i]
    if not fits(trial):
        raise ValueError("That order does not fit, because a widget needs 2 spaces side by side")
    items[:] = trial
    return j


def add_page(cfg, name, kind=None):
    if len(cfg["pages"]) >= MAX_PAGES:
        raise ValueError(f"You can have up to {MAX_PAGES} pages")
    page = {"name": _name(name) or (KINDS[kind] if kind else f"Page {len(cfg['pages']) + 1}"), "items": []}
    if kind:
        page["kind"] = kind
    cfg["pages"].append(page)
    return len(cfg["pages"]) - 1


def _name(name):
    name = " ".join(name.split())
    if len(name) > 20:
        raise ValueError("Keep page names under 20 letters")
    return name


def rename_page(cfg, i, name):
    name = _name(name)
    if not name:
        raise ValueError("Type a page name")
    _page(cfg, i)["name"] = name


def delete_page(cfg, i):
    _page(cfg, i)
    if len(cfg["pages"]) == 1:
        raise ValueError("Keep at least one page")
    cfg["pages"].pop(i)


def move_page(cfg, i, delta):
    j = i + delta
    if 0 <= i < len(cfg["pages"]) and 0 <= j < len(cfg["pages"]):
        cfg["pages"][i], cfg["pages"][j] = cfg["pages"][j], cfg["pages"][i]
        return j
    return i


def remove_everywhere(cfg, item):
    for p in cfg["pages"]:
        p["items"] = [x for x in p["items"] if x != item]
