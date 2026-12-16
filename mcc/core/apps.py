"""Your apps for the notch's Apps page: the list, their real icons, and opening them.

Apps are found the way the Start menu lists them (name and app ID), so Store apps
like WhatsApp and Spotify work the same as Chrome or VS Code."""
import ctypes
import hashlib
import json
import logging
import subprocess
from ctypes import wintypes

from .paths import data_dir

KEY = "notch_apps"
MAX_APPS = 36
COLS = 6
DEFAULTS = ["Google Chrome", "Claude", "WhatsApp", "Spotify", "Visual Studio Code", "File Explorer",
            "Calculator", "Notepad", "Photos", "Settings"]
# What the Start menu calls the built-in ones, so the defaults work without asking Windows.
KNOWN = {
    "File Explorer": "Microsoft.Windows.Explorer",
    "Calculator": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
    "Notepad": "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\notepad.exe",
    "Photos": "Microsoft.Windows.Photos_8wekyb3d8bbwe!App",
    "Settings": "windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel",
}
_installed = None


def installed(refresh=False):
    """Every app in the Start menu as [{"name", "id"}], sorted by name. Takes about a second the first time."""
    global _installed
    if _installed is not None and not refresh:
        return _installed
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True, timeout=30, creationflags=0x08000000)
        rows = json.loads(out.stdout.decode("utf-8", "replace") or "[]")
        rows = [rows] if isinstance(rows, dict) else rows
        seen, apps = set(), []
        for r in rows:
            name, aid = (r.get("Name") or "").strip(), (r.get("AppID") or "").strip()
            if name and aid and aid.lower() not in seen and not name.lower().startswith(("uninstall", "readme")):
                seen.add(aid.lower())
                apps.append({"name": name, "id": aid})
        _installed = sorted(apps, key=lambda a: a["name"].lower())
    except Exception:
        logging.exception("Could not list apps")
        _installed = [{"name": n, "id": i} for n, i in KNOWN.items()]
    return _installed


def mine(db):
    """Your Apps page, in order. The first time, the usual apps that are on this PC."""
    saved = db.get(KEY)
    if saved is None:
        found = {a["name"]: a["id"] for a in installed()}
        saved = [{"name": n, "id": found.get(n) or KNOWN.get(n)} for n in DEFAULTS if found.get(n) or KNOWN.get(n)]
        db.set(KEY, saved)
    return saved


def add(db, app):
    apps = mine(db)
    if any(a["id"] == app["id"] for a in apps):
        raise ValueError(f"{app['name']} is already on your Apps page")
    if len(apps) >= MAX_APPS:
        raise ValueError(f"The Apps page holds up to {MAX_APPS} apps")
    apps.append({"name": app["name"], "id": app["id"]})
    db.set(KEY, apps)


def remove(db, aid):
    db.set(KEY, [a for a in mine(db) if a["id"] != aid])


def move(db, aid, delta):
    apps = mine(db)
    i = next((k for k, a in enumerate(apps) if a["id"] == aid), None)
    if i is not None and 0 <= i + delta < len(apps):
        apps[i], apps[i + delta] = apps[i + delta], apps[i]
        db.set(KEY, apps)


# -- opening -------------------------------------------------------------
user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [EnumProc, wintypes.LPARAM]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.GetWindow.restype = wintypes.HWND
user32.IsIconic.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
NO_FOCUS = {"File Explorer"}                    # its windows are named after folders: always open a new one


def find_window(name):
    """A visible window that belongs to the app, judged by its title ("… - Google Chrome", "Spotify")."""
    found = []
    low = name.lower()
    short = low.split()[-1] if low.startswith(("google ", "microsoft ")) else low

    def check(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):       # not owned by another window
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            t = buf.value.lower().strip()
            if t and (t == low or t.endswith(" - " + low) or t.endswith(" - " + short) or t.startswith(low + " ")
                      or t == short):
                found.append(hwnd)
                return False
        return True
    user32.EnumWindows(EnumProc(check), 0)
    return found[0] if found else None


def open_app(app, new_window=False):
    """Brings the app's window to the front if it is open, else starts it.
    `new_window` always starts it again, which opens another window in most apps."""
    if not new_window and app["name"] not in NO_FOCUS:
        hwnd = find_window(app["name"])
        if hwnd:
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)                       # restore
            user32.SetForegroundWindow(hwnd)
            return "focused"
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app["id"]], creationflags=0x08000000)
    return "started"


# -- icons ---------------------------------------------------------------
class GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


IID_IMAGE_FACTORY = GUID(0xBCC18B79, 0xBA16, 0x442F, (ctypes.c_ubyte * 8)(0x80, 0xC4, 0x8A, 0x59, 0xC3, 0x0C, 0x46, 0x3B))
shell32 = ctypes.windll.shell32
shell32.SHCreateItemFromParsingName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(GUID),
                                                ctypes.POINTER(ctypes.c_void_p)]
GetImage = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, SIZE, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32), ("biHeight", ctypes.c_int32),
                ("biPlanes", ctypes.c_uint16), ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32), ("biYPelsPerMeter", ctypes.c_int32),
                ("biClrUsed", ctypes.c_uint32), ("biClrImportant", ctypes.c_uint32)]


class _BITMAP(ctypes.Structure):
    _fields_ = [("bmType", ctypes.c_long), ("bmWidth", ctypes.c_long), ("bmHeight", ctypes.c_long),
                ("bmWidthBytes", ctypes.c_long), ("bmPlanes", ctypes.c_uint16), ("bmBitsPixel", ctypes.c_uint16),
                ("bmBits", ctypes.c_void_p)]


def _image_from_hbitmap(hbm):
    """A QImage of a Windows bitmap, always the right way up. Qt's own fromHBITMAP turns the bitmaps
    Windows gives for app icons upside down, so the pixels are read here, top row first."""
    from PySide6.QtGui import QImage
    gdi = ctypes.windll.gdi32
    gdi.GetObjectW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    gdi.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
                              ctypes.c_void_p, ctypes.c_uint]
    bm = _BITMAP()
    if not gdi.GetObjectW(ctypes.c_void_p(hbm), ctypes.sizeof(bm), ctypes.byref(bm)):
        return QImage()
    w, h = bm.bmWidth, abs(bm.bmHeight)
    info = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), w, -h, 1, 32, 0)   # negative height: top row first
    buf = ctypes.create_string_buffer(w * h * 4)
    dc = ctypes.windll.user32.GetDC(None)
    try:
        rows = gdi.GetDIBits(ctypes.c_void_p(dc), ctypes.c_void_p(hbm), 0, h, buf, ctypes.byref(info), 0)
    finally:
        ctypes.windll.user32.ReleaseDC(None, ctypes.c_void_p(dc))
    if rows != h:
        return QImage()
    img = QImage(buf.raw, w, h, w * 4, QImage.Format_ARGB32_Premultiplied).copy()
    if not any(buf.raw[3::4]):                      # no see-through information at all: treat it as solid
        img = img.convertToFormat(QImage.Format_RGB32)
    return img


def _hbitmap(aid, size):
    ole = ctypes.windll.ole32
    ole.CoInitialize(None)
    item = ctypes.c_void_p()
    hr = shell32.SHCreateItemFromParsingName("shell:AppsFolder\\" + aid, None, ctypes.byref(IID_IMAGE_FACTORY),
                                             ctypes.byref(item))
    if hr != 0 or not item.value:
        return None
    vtbl = ctypes.cast(ctypes.cast(item, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    hbm = ctypes.c_void_p()
    try:
        hr = GetImage(vtbl[3])(item, SIZE(size, size), 0x1 | 0x4, ctypes.byref(hbm))    # bigger is ok, icon only
    finally:
        Release(vtbl[2])(item)
    return hbm.value if hr == 0 else None


_packages = None


def _package_folders():
    """{package family: install folder} for Store apps, asked once."""
    global _packages
    if _packages is None:
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-AppxPackage | "
                 "Select-Object PackageFamilyName, InstallLocation | ConvertTo-Json -Compress"],
                capture_output=True, timeout=30, creationflags=0x08000000)
            rows = json.loads(out.stdout.decode("utf-8", "replace") or "[]")
            rows = [rows] if isinstance(rows, dict) else rows
            _packages = {r["PackageFamilyName"]: r["InstallLocation"] for r in rows
                         if r.get("PackageFamilyName") and r.get("InstallLocation")}
        except Exception:
            logging.exception("Could not list Store packages")
            _packages = {}
    return _packages


def _store_logo(aid, size):
    """The plain logo a Store app ships (no coloured square behind it), or None."""
    import re
    import xml.etree.ElementTree as ET
    from pathlib import Path
    if "!" not in aid:
        return None
    family, app_id = aid.split("!", 1)
    folder = _package_folders().get(family)
    if not folder:
        return None
    root = ET.parse(Path(folder) / "AppxManifest.xml").getroot()
    logo = None
    for el in root.iter():
        if el.tag.endswith("}Application") and el.get("Id", "").lower() == app_id.lower():
            for child in el.iter():
                if child.tag.endswith("}VisualElements") and child.get("Square44x44Logo"):
                    logo = child.get("Square44x44Logo")
            break
    if not logo:
        return None
    logo = Path(folder) / logo.replace("\\", "/")
    stem = logo.stem
    best = []
    for f in logo.parent.glob(stem + ".*.png"):
        m = re.fullmatch(re.escape(stem) + r"\.targetsize-(\d+)_altform-unplated\.png", f.name, re.I)
        if m:
            best.append((int(m.group(1)), f))
    if not best:
        for f in logo.parent.glob(stem + ".scale-*.png"):
            m = re.search(r"scale-(\d+)", f.name)
            best.append((int(m.group(1)) * 44 // 100 if m else 0, f))
    if not best and logo.exists():
        best = [(44, logo)]
    if not best:
        return None
    bigger = [b for b in best if b[0] >= size]
    return str(min(bigger)[1] if bigger else max(best)[1])


def icon_file(app, size=64):
    """A PNG of the app's own icon, made once and kept in the data folder. None if Windows has none."""
    folder = data_dir() / "appicons"
    folder.mkdir(exist_ok=True)
    path = folder / (hashlib.md5(f"{app['id']}|{size}|3".encode()).hexdigest() + ".png")
    if path.exists():
        return str(path)
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage
        try:
            logo = _store_logo(app["id"], size)
        except Exception:
            logging.exception("Store logo failed for %s", app.get("name"))
            logo = None
        if logo:
            img = QImage(logo)
            if not img.isNull():
                img.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(str(path))
                return str(path)
        hbm = _hbitmap(app["id"], size)
        if not hbm:
            return None
        try:
            img = _image_from_hbitmap(hbm)
        finally:
            ctypes.windll.gdi32.DeleteObject(ctypes.c_void_p(hbm))
        if img.isNull():
            return None
        img.save(str(path))
        return str(path)
    except Exception:
        logging.exception("No icon for %s", app.get("name"))
        return None
