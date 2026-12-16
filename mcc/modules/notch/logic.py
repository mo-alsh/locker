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
KINDS = {"apps": "Apps", "lists": "Lists", "music": "Music"}   # pages that show something of their own, not a grid
KIND_ICONS = {"apps": "@apps", "lists": "@tasks", "music": "@music"}
APP_DUPES = {"explorer", "winsettings", "calc", "notepad", "claude"}   # these live on the Apps page now
VERSION = 7
GONE = ("gym.", "arabic.")                        # widgets and shortcuts from parts taken out of the app
GONE_SHORTCUTS = {"page.gym", "page.arabic"}
PERFORMANCE = [{"w": f"pc.{k}"} for k in ("cpu", "gpu", "ram", "net", "disk", "power")]
# Version 4 filled every empty space with these. Version 5 takes them back off the end of each page.
FILLERS = PERFORMANCE + [{"s": s} for s in ("taskview", "start", "mute", "play", "cut", "snipsfolder", "screenshot",
                                            "volup", "voldown", "emoji", "desktop")]
SNIPS = [{"s": "snipsave"}, {"s": "snipsfolder"}, {"s": "clipboard"}]
SHORTCUTS = [{"s": s} for s in ("taskmgr", "desktop", "lock", "taskview",
                                "screenrecord", "record30", "reopentab", "emoji",
                                "quicksettings", "textgrab", "snapleft", "snapright")]
# Everything the Shortcuts page held before version 7. A page with only these gets the new set.
OLD_SHORTCUTS = {"snippingtool", "taskmgr", "desktop", "emoji", "lock", "taskview", "undo", "redo", "cut",
                 "selectall", "save", "textgrab", "start", "screenshot", "volup", "voldown"}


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
    "enabled": True, "size": 100, "pill_size": 100, "opacity": 87, "show_pill": True, "labels": True, "open_on": "Hover", "hide_fullscreen": True,
    "x_offset": 0,                     # how far you dragged the pill from the middle, in pixels
    "style": STYLES[1], "v": VERSION,
    "pill": {"clock": True, "study": True, "timers": True, "stats": True},
    "pages": [
        {"name": "Main", "items": [{"w": "clock"}, {"w": "study.session"}, {"w": "timers"}, {"w": "study.deadline"},
                                   {"s": "snip"}, {"s": "copy"}, {"s": "paste"}, {"s": "clipboard"}]},
        {"name": "Apps", "kind": "apps", "items": []},
        {"name": "Shortcuts", "items": copy.deepcopy(SHORTCUTS)},
        {"name": "Lists", "kind": "lists", "items": []},
        {"name": "Snips", "items": SNIPS},
        {"name": "Performance", "items": PERFORMANCE},
        {"name": "Music", "kind": "music", "items": []},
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
    if old < 5:
        tidy(cfg)
    if old < 6:                                  # the Start menu shortcut became the Text extractor
        have = any({"s": "textgrab"} in p["items"] for p in cfg["pages"])
        for p in cfg["pages"]:
            if {"s": "start"} in p["items"]:
                i = p["items"].index({"s": "start"})
                if have:
                    p["items"].pop(i)
                else:
                    p["items"][i], have = {"s": "textgrab"}, True
    if old < 7:                                  # the new set of shortcuts, unless you changed the page yourself
        for p in cfg["pages"]:
            if (p.get("name") == "Shortcuts" and not kind(p)
                    and all(i.get("s") in OLD_SHORTCUTS for i in p["items"])):
                p["items"] = copy.deepcopy(SHORTCUTS)
    cfg["v"] = VERSION


def tidy(cfg):
    """Puts every page back in order, one kind of thing per page: shortcuts on Shortcuts, snips on
    Snips, PC numbers on Performance, and a Music page. Today and PC pages are replaced."""
    pages = []
    for p in cfg["pages"]:
        name = p.get("name", "").strip().lower()
        if kind(p):
            pages.append(p)
            continue
        if name in ("today", "pc", "performance", "music"):
            continue
        items = [i for i in p["items"] if not str(i.get("w", "")).startswith("pc.")]
        while items and items[-1] in FILLERS:       # what version 4 squeezed in at the end
            items.pop()
        if name == "snips":
            items = copy.deepcopy(SNIPS)
        p["items"] = items
        pages.append(p)
    names = {p.get("name", "").strip().lower() for p in pages}
    kinds = {kind(p) for p in pages}
    if "snips" not in names:
        at = next((i + 1 for i, p in enumerate(pages) if kind(p) == "lists"), len(pages))
        pages.insert(at, {"name": "Snips", "items": copy.deepcopy(SNIPS)})
    pages.append({"name": "Performance", "items": copy.deepcopy(PERFORMANCE)})
    if "music" not in kinds:
        pages.append({"name": "Music", "kind": "music", "items": []})
    cfg["pages"] = pages[:MAX_PAGES]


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
    """Adds to the preferred page if it has room, else to a Pinned page, so things never land
    on a page about something else (like Snips or Performance). Returns the page number used."""
    for i, p in enumerate(cfg["pages"]):
        if item in p["items"]:
            return i
    pinned = [i for i, p in enumerate(cfg["pages"]) if not kind(p) and p["name"].startswith("Pinned")]
    for i in [prefer] + pinned:
        if 0 <= i < len(cfg["pages"]) and not kind(cfg["pages"][i]) and fits(cfg["pages"][i]["items"] + [item]):
            cfg["pages"][i]["items"].append(item)
            return i
    add_page(cfg, "Pinned" if not pinned else f"Pinned {len(pinned) + 1}")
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
