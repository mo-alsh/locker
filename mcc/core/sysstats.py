"""CPU, GPU, memory and network use, read from Windows' own performance counters.
Call `read()` every second or two; each value is None until Windows has it."""
import ctypes
import logging
from ctypes import wintypes

kernel32 = ctypes.windll.kernel32


class FILETIME(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]

    def value(self):
        return (self.hi << 32) | self.lo


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


class PDH_FMT_COUNTERVALUE(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class PDH_FMT_COUNTERVALUE_ITEM(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", PDH_FMT_COUNTERVALUE)]


PDH_FMT_DOUBLE, PDH_MORE_DATA = 0x200, 0x800007D2
pdh = ctypes.windll.pdh
pdh.PdhOpenQueryW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
pdh.PdhAddEnglishCounterW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
pdh.PdhCollectQueryData.argtypes = [ctypes.c_void_p]
pdh.PdhGetFormattedCounterArrayW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                             ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
pdh.PdhGetFormattedCounterArrayW.restype = wintypes.DWORD

COUNTERS = {
    "gpu": r"\GPU Engine(*engtype_3D)\Utilization Percentage",
    "down": r"\Network Interface(*)\Bytes Received/sec",
    "up": r"\Network Interface(*)\Bytes Sent/sec",
}


class Stats:
    def __init__(self):
        self.last_cpu = None
        self.query, self.counters = None, {}
        try:
            q = ctypes.c_void_p()
            if pdh.PdhOpenQueryW(None, None, ctypes.byref(q)) == 0:
                self.query = q
                for k, path in COUNTERS.items():
                    c = ctypes.c_void_p()
                    if pdh.PdhAddEnglishCounterW(q, path, None, ctypes.byref(c)) == 0:
                        self.counters[k] = c
                pdh.PdhCollectQueryData(q)
        except Exception:
            logging.exception("Performance counters are not available")

    def cpu(self):
        idle, kern, user = FILETIME(), FILETIME(), FILETIME()
        if not kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
            return None
        now = (idle.value(), kern.value() + user.value())
        last, self.last_cpu = self.last_cpu, now
        if not last or now[1] == last[1]:
            return None
        busy = 1 - (now[0] - last[0]) / (now[1] - last[1])        # kernel time includes idle time
        return max(0.0, min(100.0, busy * 100))

    def memory(self):
        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(m)
        if not kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None, None, None
        used = (m.ullTotalPhys - m.ullAvailPhys) / 2 ** 30
        return float(m.dwMemoryLoad), used, m.ullTotalPhys / 2 ** 30

    def _sum(self, key):
        c = self.counters.get(key)
        if c is None:
            return None
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        r = pdh.PdhGetFormattedCounterArrayW(c, PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), None)
        if r != PDH_MORE_DATA or not size.value:
            return None
        buf = (ctypes.c_byte * size.value)()
        r = pdh.PdhGetFormattedCounterArrayW(c, PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), buf)
        if r != 0:
            return None
        items = ctypes.cast(buf, ctypes.POINTER(PDH_FMT_COUNTERVALUE_ITEM))
        total = 0.0
        for i in range(count.value):
            name = (items[i].szName or "").lower()
            if key != "gpu" and ("loopback" in name or "isatap" in name or "teredo" in name):
                continue
            if items[i].FmtValue.CStatus in (0, 1):
                total += items[i].FmtValue.doubleValue
        return total

    def read(self):
        """{"cpu": %, "gpu": %, "ram": %, "ram_used": GB, "ram_total": GB, "down": bytes/s, "up": bytes/s}"""
        if self.query is not None:
            try:
                pdh.PdhCollectQueryData(self.query)
            except Exception:
                logging.exception("Counter read failed")
        ram, used, total = self.memory()
        gpu = self._sum("gpu")
        return {"cpu": self.cpu(), "gpu": None if gpu is None else min(100.0, gpu), "ram": ram, "ram_used": used,
                "ram_total": total, "down": self._sum("down"), "up": self._sum("up")}


def speed(b):
    """Bytes per second as words: 0 KB/s, 850 KB/s, 12.4 MB/s."""
    if b is None:
        return "–"
    if b >= 1024 ** 2:
        return f"{b / 1024 ** 2:.1f} MB/s"
    return f"{b / 1024:.0f} KB/s"


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte),
                ("SystemStatusFlag", ctypes.c_ubyte), ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


def power():
    """{"battery": % or None (no battery), "plugged": True/False/None, "charging": bool, "minutes_left": int or None,
    "saver": bool}"""
    s = SYSTEM_POWER_STATUS()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return {"battery": None, "plugged": None, "charging": False, "minutes_left": None, "saver": False}
    no_battery = s.BatteryFlag == 128 or s.BatteryLifePercent == 255
    return {"battery": None if no_battery else int(s.BatteryLifePercent),
            "plugged": {0: False, 1: True}.get(s.ACLineStatus),
            "charging": bool(s.BatteryFlag & 8),
            "minutes_left": None if s.BatteryLifeTime in (0xFFFFFFFF, 0) else s.BatteryLifeTime // 60,
            "saver": bool(s.SystemStatusFlag & 1)}


def disk(drive=None):
    """(free GB, total GB, used %) for the Windows drive, or None."""
    import os
    import shutil
    try:
        u = shutil.disk_usage(drive or os.environ.get("SystemDrive", "C:") + "\\")
    except OSError:
        return None
    return u.free / 2 ** 30, u.total / 2 ** 30, 100 * u.used / u.total if u.total else 0.0


def size(gb):
    return f"{gb / 1024:.1f} TB" if gb >= 1000 else f"{gb:.0f} GB"


_stats = None
_latest = [0.0, None]


def latest(max_age=0.9):
    """The last reading if it is fresh, so several widgets can share one each second."""
    import time
    now = time.monotonic()
    if _latest[1] is None or now - _latest[0] > max_age:
        _latest[:] = [now, stats().read()]
    return _latest[1]


def stats():
    global _stats
    if _stats is None:
        _stats = Stats()
    return _stats
