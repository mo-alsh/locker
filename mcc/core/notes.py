"""Checklists and notes, saved in the settings store. Used by the Lists & Notes page and the notch."""
import time
import uuid

LISTS, NOTES = "checklists", "notes"


def _id():
    return uuid.uuid4().hex[:8]


def _clean(text, most, what):
    text = " ".join((text or "").split())
    if not text:
        raise ValueError(f"Type a {what}")
    if len(text) > most:
        raise ValueError(f"Keep the {what} under {most} letters")
    return text


# -- checklists -----------------------------------------------------------
def checklists(db):
    saved = db.get(LISTS)
    if saved is None:
        saved = [{"id": _id(), "name": "To do", "items": []}]
        db.set(LISTS, saved)
    return saved


def get_list(db, lid):
    for l in checklists(db):
        if l["id"] == lid:
            return l
    raise ValueError("That list no longer exists")


def _save_lists(db, lists):
    db.set(LISTS, lists)


def new_list(db, name):
    lists = checklists(db)
    l = {"id": _id(), "name": _clean(name, 40, "list name"), "items": []}
    lists.append(l)
    _save_lists(db, lists)
    return l["id"]


def rename_list(db, lid, name):
    lists = checklists(db)
    for l in lists:
        if l["id"] == lid:
            l["name"] = _clean(name, 40, "list name")
    _save_lists(db, lists)


def delete_list(db, lid):
    lists = [l for l in checklists(db) if l["id"] != lid]
    if not lists:
        lists = [{"id": _id(), "name": "To do", "items": []}]
    _save_lists(db, lists)


def add_item(db, lid, text):
    lists = checklists(db)
    for l in lists:
        if l["id"] == lid:
            l["items"].append({"id": _id(), "text": _clean(text, 200, "task"), "done": False})
            _save_lists(db, lists)
            return
    raise ValueError("That list no longer exists")


def _item(db, lid, iid, change):
    lists = checklists(db)
    for l in lists:
        if l["id"] == lid:
            change(l)
    _save_lists(db, lists)


def toggle(db, lid, iid, done=None):
    def change(l):
        for i in l["items"]:
            if i["id"] == iid:
                i["done"] = (not i["done"]) if done is None else bool(done)
    _item(db, lid, iid, change)


def edit_item(db, lid, iid, text):
    text = _clean(text, 200, "task")

    def change(l):
        for i in l["items"]:
            if i["id"] == iid:
                i["text"] = text
    _item(db, lid, iid, change)


def remove_item(db, lid, iid):
    _item(db, lid, iid, lambda l: l.__setitem__("items", [i for i in l["items"] if i["id"] != iid]))


def clear_done(db, lid):
    _item(db, lid, None, lambda l: l.__setitem__("items", [i for i in l["items"] if not i["done"]]))


def progress(l):
    return sum(i["done"] for i in l["items"]), len(l["items"])


# -- notes ----------------------------------------------------------------
def notes(db, blank=False):
    """Newest first. Empty notes (a new tab you have not typed in yet) only with `blank`."""
    return sorted([n for n in db.get(NOTES) or [] if blank or not is_blank(n)], key=lambda n: -n.get("updated", 0))


def is_blank(n):
    return not n.get("title", "").strip() and not n.get("text", "").strip()


def label(n):
    """What a note is called: its title, else its first line, else New note."""
    first = n.get("text", "").strip().splitlines()
    return n.get("title") or (first[0][:60] if first else "New note")


def blank_note(db):
    """An empty note for a new tab. Returns its id."""
    nid = _id()
    db.set(NOTES, (db.get(NOTES) or []) + [{"id": nid, "title": "", "text": "", "updated": time.time()}])
    return nid


def get_note(db, nid):
    for n in notes(db, blank=True):
        if n["id"] == nid:
            return n
    raise ValueError("That note no longer exists")


def save_note(db, title, text, nid=None, keep_title=False):
    """Creates or updates a note. Returns its id. With `keep_title`, an empty title stays empty
    (the notch shows the first line instead) and an empty note is allowed."""
    title = " ".join((title or "").split())[:60]
    text = (text or "").rstrip()
    if not title and not text and not keep_title:
        raise ValueError("The note is empty")
    if not title and text.strip() and not keep_title:
        title = text.strip().splitlines()[0][:60]
    all_notes = db.get(NOTES) or []
    for n in all_notes:
        if n["id"] == nid:
            n.update(title=title, text=text, updated=time.time())
            break
    else:
        nid = _id()
        all_notes.append({"id": nid, "title": title, "text": text, "updated": time.time()})
    db.set(NOTES, all_notes)
    return nid


def delete_note(db, nid):
    db.set(NOTES, [n for n in (db.get(NOTES) or []) if n["id"] != nid])
