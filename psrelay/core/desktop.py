"""What PSRelay asks Windows about itself and the screen (v2.41): is it open
already, where its window was, the clock's format, and whether HDR is on.

Every question answers None, or does nothing, when Windows can't say, so none
of them can stop PSRelay from starting."""

from __future__ import annotations

import sys

WINDOW_LIMIT = 100_000  # pixels: anything further out is a damaged setting


def _windows() -> bool:
    return sys.platform == "win32"


# ---- one PSRelay at a time ---------------------------------------------------
_lock = None  # the mutex's handle, held until PSRelay closes


def claim(name: str = "Local\\PSRelay.App") -> bool:
    """True when this is the only PSRelay. Otherwise the open one comes to the
    front and the answer is False. One that is just closing is waited for, and
    one that hangs without a window doesn't keep a new one from starting."""
    global _lock
    if not _windows():
        return True
    try:
        import ctypes

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.restype = ctypes.c_void_p
        k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        _lock = k.CreateMutexW(None, 0, name)
        if not _lock:
            return True

        def mine(ms: int) -> bool:
            return k.WaitForSingleObject(_lock, ms) in (0, 0x80)  # free, or its owner is gone

        if mine(0):
            return True
        for _ in range(12):  # it may still be opening
            if raise_open_window():
                return mine(800)  # was it on its way out?
            if mine(250):
                return True
        return True
    except Exception:
        return True


def raise_open_window() -> bool:
    """Bring another PSRelay's window (or its stream) to the front."""
    import ctypes
    import os

    u = ctypes.WinDLL("user32", use_last_error=True)
    found: dict[str, int] = {}
    proto = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    for fn in (u.IsWindowVisible, u.IsIconic, u.SetForegroundWindow):
        fn.argtypes = [ctypes.c_void_p]
    u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetClassNameW.argtypes = u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint)]
    u.EnumWindows.argtypes = [proto, ctypes.c_void_p]

    def look(hwnd, _):
        pid, cls, title = ctypes.c_uint(), ctypes.create_unicode_buffer(128), ctypes.create_unicode_buffer(128)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != os.getpid() and u.IsWindowVisible(hwnd):
            u.GetClassNameW(hwnd, cls, 128)
            u.GetWindowTextW(hwnd, title, 128)
            kind = window_kind(cls.value, title.value)
            if kind:
                found.setdefault(kind, hwnd)
        return 1

    u.EnumWindows(proto(look), None)
    hwnd = found.get("app") or found.get("stream")
    if not hwnd:
        return False
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)  # SW_RESTORE
    u.SetForegroundWindow(hwnd)
    return True


def window_kind(cls: str, title: str) -> str | None:
    """PSRelay's own window or its stream's. Not a folder that is called PSRelay."""
    if cls == "PSRelayStream":
        return "stream"
    return "app" if title == "PSRelay" and cls.startswith("WindowsForms") else None


# ---- the window's size and place ---------------------------------------------
def clean_place(raw) -> list[int]:
    """[left, top, right, bottom, maximised], or [] when it can't be a window."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 5 or not all(type(v) is int and abs(v) <= WINDOW_LIMIT for v in raw):
        return []
    left, top, right, bottom, big = raw
    return [left, top, right, bottom, int(bool(big))] if right - left >= 400 and bottom - top >= 300 else []


def _placement():
    import ctypes
    from ctypes import wintypes as w

    class WINDOWPLACEMENT(ctypes.Structure):
        _fields_ = [("length", w.UINT), ("flags", w.UINT), ("showCmd", w.UINT), ("ptMin", w.POINT), ("ptMax", w.POINT), ("rc", w.RECT)]

    u = ctypes.WinDLL("user32", use_last_error=True)
    for fn in (u.GetWindowPlacement, u.SetWindowPlacement):
        fn.argtypes = [w.HWND, ctypes.POINTER(WINDOWPLACEMENT)]
    p = WINDOWPLACEMENT(length=ctypes.sizeof(WINDOWPLACEMENT))
    return u, p, ctypes.byref(p)


def window_place(hwnd: int) -> list[int]:
    if not _windows() or not hwnd:
        return []
    try:
        u, p, ref = _placement()
        if not u.GetWindowPlacement(hwnd, ref):
            return []
        return clean_place([p.rc.left, p.rc.top, p.rc.right, p.rc.bottom, int(p.showCmd == 3 or bool(p.flags & 2))])
    except Exception:
        return []


def put_window(hwnd: int, place) -> bool:
    """Windows moves it back on screen itself when that monitor is gone."""
    place = clean_place(place)
    if not _windows() or not hwnd or not place:
        return False
    try:
        u, p, ref = _placement()
        if not u.GetWindowPlacement(hwnd, ref):
            return False
        p.flags = 0
        p.rc.left, p.rc.top, p.rc.right, p.rc.bottom = place[:4]
        p.showCmd = 3 if place[4] else 1  # maximised, or normal
        return bool(u.SetWindowPlacement(hwnd, ref))
    except Exception:
        return False


# ---- the clock and the screen --------------------------------------------------
def clock24() -> bool | None:
    """Does Windows' clock count to 24? None when it can't be asked."""
    if not _windows():
        return None
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(80)
        ok = ctypes.WinDLL("kernel32").GetLocaleInfoEx(None, 0x79, buf, 80)  # LOCALE_SSHORTTIME
        return "H" in buf.value if ok else None
    except Exception:
        return None


def hdr_of(flags: list[int]) -> str:
    """Windows' colour flags of every screen in use: "on", "off" (a screen can,
    Windows doesn't) or "none". Bit 0: it can, bit 1: on, bit 2: only wide colour."""
    if any(f & 2 and not f & 4 for f in flags):
        return "on"
    return "off" if any(f & 1 for f in flags) else "none"


def hdr_state() -> str | None:
    if not _windows():
        return None
    try:
        import ctypes
        import struct

        u = ctypes.WinDLL("user32")
        paths, modes = ctypes.c_uint(), ctypes.c_uint()
        if u.GetDisplayConfigBufferSizes(2, ctypes.byref(paths), ctypes.byref(modes)):  # QDC_ONLY_ACTIVE_PATHS
            return None
        path_buf, mode_buf = ctypes.create_string_buffer(72 * paths.value), ctypes.create_string_buffer(64 * modes.value)
        if u.QueryDisplayConfig(2, ctypes.byref(paths), path_buf, ctypes.byref(modes), mode_buf, None):
            return None
        flags = []
        for i in range(paths.value):
            adapter, target = struct.unpack_from("<8sI", path_buf, 72 * i + 20)  # DISPLAYCONFIG_PATH_TARGET_INFO
            info = ctypes.create_string_buffer(struct.pack("<II8sIIII", 9, 32, adapter, target, 0, 0, 0), 32)  # GET_ADVANCED_COLOR_INFO
            if u.DisplayConfigGetDeviceInfo(info) == 0:
                flags.append(struct.unpack_from("<I", info, 20)[0])
        return hdr_of(flags)
    except Exception:
        return None
