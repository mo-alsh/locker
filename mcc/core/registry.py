"""Finds the modules, and the notch widgets each one offers.

A module adds widgets with MODULE["widgets"] = [{"id", "title", "icon", "make"}],
where make(app) returns a tiles.Tile.
"""
import importlib
import logging
import pkgutil

from .. import modules


def discover():
    """Every package in mcc/modules that defines MODULE becomes a page."""
    found = []
    for info in pkgutil.iter_modules(modules.__path__):
        try:
            mod = importlib.import_module(f"{modules.__name__}.{info.name}")
            if hasattr(mod, "MODULE"):
                found.append(mod.MODULE)
        except Exception:
            logging.exception("Module %s failed to load", info.name)
    return sorted(found, key=lambda m: m["order"])


def widgets(db=None):
    """{widget id: spec}, grouped by module in menu order. With db, uses your own names and symbols."""
    from . import shortcuts
    mine = shortcuts.labels(db) if db is not None else {}
    out = {}
    for m in discover():
        for w in m.get("widgets", ()):
            spec = {**w, "module": m["title"], "module_id": m["id"]}
            out[w["id"]] = shortcuts.apply_label(spec, mine.get(f"w:{w['id']}"), "title")
    return out
