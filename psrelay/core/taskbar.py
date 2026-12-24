"""PSRelay's icon on the Windows taskbar fills while it wakes and connects
(v2.39), so the progress can be seen from another window. Windows'
ITaskbarList3 through ctypes; anything that fails is only logged once."""

from __future__ import annotations

import ctypes
import os
import sys
import threading

NONE, NORMAL = 0, 2  # TBPF_*
_CLSID, _IID = "{56FDF344-FD6D-11d0-958A-006097C9A090}", "{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}"
_failed = False


def wanted(evt: dict) -> tuple[int, int] | None:
    """(state, percent) a stream event asks for, or None to leave it as it is."""
    if evt.get("type") == "progress":
        n = len(evt.get("steps") or [])
        step = int(evt.get("step") or 0)
        return (NONE, 0) if not n or step >= n - 1 else (NORMAL, round(100 * (step + 1) / n))
    return (NONE, 0) if evt.get("state") in ("streaming", "stopped", "failed") else None


def follow(evt: dict) -> None:
    want = wanted(evt)
    if want and sys.platform == "win32" and not _failed:
        threading.Thread(target=_show, args=want, name="psrelay-taskbar", daemon=True).start()


def _show(state: int, percent: int) -> None:
    global _failed
    try:
        from .embed import _find_window

        hwnd = _find_window(os.getpid(), "PSRelay")
        if not hwnd:
            return
        ole = ctypes.WinDLL("ole32")
        ole.CoInitializeEx(None, 0)
        try:
            ids = []
            for text in (_CLSID, _IID):
                g = (ctypes.c_ubyte * 16)()
                ole.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
                ids.append(g)
            obj = ctypes.c_void_p()
            if ole.CoCreateInstance(ctypes.byref(ids[0]), None, 1, ctypes.byref(ids[1]), ctypes.byref(obj)) != 0 or not obj:
                raise OSError("no taskbar list")
            table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))

            def method(slot, *kinds):
                return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[slot])

            method(3)(obj)  # HrInit
            if state != NONE:
                method(9, ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_ulonglong)(obj, hwnd, percent, 100)  # SetProgressValue
            method(10, ctypes.c_void_p, ctypes.c_int)(obj, hwnd, state)  # SetProgressState
            method(2)(obj)  # Release
        finally:
            ole.CoUninitialize()
    except Exception as e:
        _failed = True
        from .applog import log

        log.info("taskbar progress not shown: %s", e)
