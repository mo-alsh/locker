"""Cleaner logic. Sorting only moves files. Deleting only ever means the Recycle
Bin, and only after the page has asked for confirmation."""
import ctypes
import hashlib
import os
import shutil
import time
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QFile

from ...core.db import now

TYPES = {
    "Documents": "pdf doc docx odt rtf txt md epub",
    "Spreadsheets": "xls xlsx csv ods",
    "Presentations": "ppt pptx odp",
    "Images": "jpg jpeg jfif png gif webp svg bmp heic ico tif tiff",
    "Videos": "mp4 mkv mov avi webm wmv",
    "Music": "mp3 wav flac m4a ogg aac",
    "Installers": "exe msi msix appx",
    "Archives": "zip rar 7z tar gz iso",
    "Code and web": "py js html htm css json java c cpp ipynb xml",
}
EXT = {e: folder for folder, exts in TYPES.items() for e in exts.split()}
SKIP_EXT = {"crdownload", "part", "tmp", "download", "opdownload", "ini", "lnk", "url"}
HIDDEN, SYSTEM, REPARSE = 0x2, 0x4, 0x400
CLOUD_ONLY = 0x1000 | 0x40000 | 0x400000            # opening these would download them
SKIP_DIRS = {"appdata", "node_modules", "$recycle.bin", "windows", "program files", "program files (x86)",
             "programdata", ".git", ".mos-command-center", ".locker"}

SCHEMA = "CREATE TABLE IF NOT EXISTS moves(id INTEGER PRIMARY KEY, batch TEXT, src TEXT, dst TEXT);"


def setup(db):
    db.ensure(SCHEMA)


def folder_for(name):
    return EXT.get(Path(name).suffix.lower().lstrip("."), "Other")


def plan_sort(root, min_age=0):
    """[(file, target folder)] for loose files in root. Subfolders stay as they are."""
    out = []
    with os.scandir(root) as it:
        for e in it:
            try:
                if not e.is_file(follow_symlinks=False):
                    continue
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            ext = Path(e.name).suffix.lower().lstrip(".")
            if ext in SKIP_EXT or st.st_file_attributes & (HIDDEN | SYSTEM | REPARSE):
                continue
            if min_age and time.time() - max(st.st_mtime, st.st_ctime) < min_age:
                continue
            out.append((Path(e.path), Path(root) / folder_for(e.name)))
    return sorted(out)


def free_name(target):
    n, p = 2, target
    while p.exists():
        p = target.with_name(f"{target.stem} ({n}){target.suffix}")
        n += 1
    return p


def run_sort(db, plan):
    """Moves files, never overwrites. Returns (moved, [problems])."""
    batch, moved, problems = now(), 0, []
    for src, folder in plan:
        try:
            folder.mkdir(exist_ok=True)
            dst = free_name(folder / src.name)
            os.rename(src, dst)                      # same drive, and fails if dst exists
            db.execute("INSERT INTO moves(batch, src, dst) VALUES(?,?,?)", (batch, str(src), str(dst)))
            moved += 1
        except OSError as e:
            problems.append(f"{src.name}: {e.strerror or e}")
    return moved, problems


def undo_sort(db):
    """Put the last batch back where it was."""
    batch = db.value("SELECT batch FROM moves ORDER BY id DESC LIMIT 1")
    back, problems = 0, []
    if not batch:
        return 0, ["Nothing to undo."]
    for r in db.query("SELECT * FROM moves WHERE batch=? ORDER BY id DESC", (batch,)):
        src, dst = Path(r["src"]), Path(r["dst"])
        try:
            if dst.exists():
                shutil.move(str(dst), str(free_name(src)))
                back += 1
            else:
                problems.append(f"{dst.name}: no longer there")
            db.execute("DELETE FROM moves WHERE id=?", (r["id"],))
            try:
                dst.parent.rmdir()                   # only works when empty
            except OSError:
                pass
        except OSError as e:
            problems.append(f"{dst.name}: {e.strerror or e}")
    return back, problems


# -- scanning -----------------------------------------------------------
def walk(root, stop=lambda: False):
    """(path, size) for normal local files. Skips links, system and cloud-only files."""
    stack = [str(root)]
    while stack and not stop():
        try:
            it = os.scandir(stack.pop())
        except OSError:
            continue
        with it:
            for e in it:
                if stop():
                    return
                try:
                    st = e.stat(follow_symlinks=False)
                    attr = st.st_file_attributes
                    if attr & (REPARSE | SYSTEM):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if e.name.lower() not in SKIP_DIRS:
                            stack.append(e.path)
                    elif not attr & (CLOUD_ONLY | HIDDEN):
                        yield e.path, st.st_size
                except OSError:
                    continue


def large_files(root, min_mb=100, limit=100, stop=lambda: False):
    found = [(p, s) for p, s in walk(root, stop) if s >= min_mb * 1024 * 1024]
    return sorted(found, key=lambda x: -x[1])[:limit]


def _hash(path, limit=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if limit:
            h.update(f.read(limit))
        else:
            while chunk := f.read(1 << 20):
                h.update(chunk)
    return h.digest()


def _group(paths, key):
    g = {}
    for p in paths:
        try:
            g.setdefault(key(p), []).append(p)
        except OSError:
            pass
    return [v for v in g.values() if len(v) > 1]


def duplicates(root, min_kb=100, stop=lambda: False):
    """[(size, [paths])]: exact copies by size, then start of file, then full content."""
    by_size = {}
    for p, s in walk(root, stop):
        if s >= min_kb * 1024:
            by_size.setdefault(s, []).append(p)
    out = []
    for size, paths in sorted(by_size.items(), reverse=True):
        if len(paths) < 2 or stop():
            continue
        for group in _group(paths, lambda p: _hash(p, 65536)):
            for same in _group(group, _hash):
                ids = {}
                for p in same:                       # hard links are one file, not copies
                    st = os.stat(p)
                    ids.setdefault((st.st_dev, st.st_ino), p)
                if len(ids) > 1:
                    out.append((size, sorted(ids.values(), key=os.path.getmtime)))
    return out


# -- deleting (Recycle Bin only) ----------------------------------------
def keeps_one(groups, chosen):
    """True if every duplicate group still has at least one copy left."""
    chosen = set(chosen)
    return all(any(p not in chosen for p in paths) for _, paths in groups)


def has_recycle_bin(path):
    root = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
    return ctypes.windll.kernel32.GetDriveTypeW(wintypes.LPCWSTR(root)) == 3      # fixed disk


def recycle(paths):
    """Returns (done, [problems]). Refuses drives without a Recycle Bin."""
    done, problems = [], []
    for p in paths:
        if not has_recycle_bin(p):
            problems.append(f"{p}: this drive has no Recycle Bin, so it was left alone")
            continue
        result = QFile.moveToTrash(p)
        ok = result[0] if isinstance(result, tuple) else result
        (done if ok else problems).append(p if ok else f"{p}: could not be moved, it may be in use")
    return done, problems


def size_text(n):
    for unit in ("B", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"
