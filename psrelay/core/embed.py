"""Show chiaki-ng's stream inside PSRelay's window, the way PXPlay plays in-app.

chiaki-ng renders with Vulkan (or OpenGL) into its own swapchain. Drawing the
video inside PSRelay's web page would add a copy and a compositing pass to
every frame, so instead chiaki-ng's stream window is framed into PSRelay's:
its title bar and border are removed, it becomes an *owned* window of PSRelay
(so it moves, minimises and stacks with it and has no taskbar button of its
own) and it is kept exactly over PSRelay's client area. Frames still go
straight from chiaki-ng's swapchain to the screen; when PSRelay is full
screen the stream covers the whole monitor, which is the lowest-latency case.

Nothing here runs per frame: the window is placed when it appears and again
only when PSRelay's own window moves or resizes.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from typing import Callable

GWL_STYLE = -16
GWL_EXSTYLE = -20
GWLP_HWNDPARENT = -8
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_POPUP = 0x80000000
WS_VISIBLE = 0x10000000
WS_EX_APPWINDOW = 0x00040000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_DLGMODALFRAME = 0x00000001
WS_EX_WINDOWEDGE = 0x00000100
WS_EX_CLIENTEDGE = 0x00000200
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
SWP_NOOWNERZORDER = 0x0200

FRAME_BITS = WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
EX_FRAME_BITS = WS_EX_APPWINDOW | WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE


def framed_style(style: int) -> int:
    """A borderless popup: no caption, border or system menu."""
    return (style & ~FRAME_BITS) | WS_POPUP


def framed_exstyle(ex: int) -> int:
    """No taskbar button of its own (owned windows don't get one without APPWINDOW)."""
    return ex & ~EX_FRAME_BITS


def pick_stream_window(candidates: list[tuple[int, int, int]]) -> int | None:
    """[(hwnd, width, height)] → the stream window: the largest real window.

    chiaki-ng also opens small frameless tool windows (its stats overlay);
    those are skipped by size.
    """
    real = [c for c in candidates if c[1] >= 320 and c[2] >= 200]
    if not real:
        return None
    return max(real, key=lambda c: c[1] * c[2])[0]


class Embedder:
    """Frames the stream window of a process (tree) into PSRelay's window."""

    def __init__(self, owner_title: str = "PSRelay", owner_pid: int | None = None):
        self.owner_title = owner_title
        self.owner_pid = owner_pid or os.getpid()
        self.owner: int | None = None
        self.hwnd: int | None = None
        self._watch: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.on_attached: Callable[[], None] | None = None

    # ---- public ------------------------------------------------------------
    def watch(self, pid_of: Callable[[], int | None], timeout_s: float = 90.0) -> None:
        """Wait (off the UI thread) for the stream window to appear, then frame it.

        Polls a few times a second only until it's found: never during a stream.
        """
        if sys.platform != "win32":
            return
        self._stop.set()
        if self._watch and self._watch.is_alive():
            self._watch.join(timeout=1)
        self._stop = threading.Event()
        stop = self._stop
        self.hwnd = None

        def run():
            end = time.monotonic() + timeout_s
            while not stop.is_set() and time.monotonic() < end:
                pid = pid_of()
                if pid:
                    hwnd = self._find(pid)
                    if hwnd:
                        self._attach(hwnd)
                        # chiaki-ng sets its stream geometry once the session
                        # starts: put it back over PSRelay a few times early on.
                        for delay in (0.4, 1.0, 2.5, 5.0):
                            if stop.wait(delay):
                                return
                            if not self.place():
                                break
                        return
                stop.wait(0.15)

        self._watch = threading.Thread(target=run, name="psrelay-embed", daemon=True)
        self._watch.start()

    def place(self) -> bool:
        """Put the stream exactly over PSRelay's client area. False if it's gone."""
        if sys.platform != "win32":
            return False
        with self._lock:
            hwnd, owner = self.hwnd, self.owner
        if not hwnd or not owner:
            return False
        u = _user32()
        if not u.IsWindow(hwnd) or not u.IsWindow(owner):
            self.hwnd = None
            return False
        # Qt can put the frame back when it changes window state.
        style = u.GetWindowLongW(hwnd, GWL_STYLE) & 0xFFFFFFFF
        want = framed_style(style) & 0xFFFFFFFF
        flags = SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_SHOWWINDOW
        if want != style:
            u.SetWindowLongW(hwnd, GWL_STYLE, _signed(want))
            flags |= SWP_FRAMECHANGED
        x, y, w, h = _client_rect_on_screen(owner)
        if w <= 0 or h <= 0:
            return True  # minimised: the owned stream window is hidden with it
        u.SetWindowPos(hwnd, 0, x, y, w, h, flags)
        return True

    def stop(self) -> None:
        self._stop.set()
        self.hwnd = None

    @property
    def attached(self) -> bool:
        return self.hwnd is not None

    # ---- internals ---------------------------------------------------------
    def _attach(self, hwnd: int) -> None:
        u = _user32()
        owner = self.owner or _find_window(self.owner_pid, self.owner_title)
        if not owner:
            return
        with self._lock:
            self.owner, self.hwnd = owner, hwnd
        style = u.GetWindowLongW(hwnd, GWL_STYLE) & 0xFFFFFFFF
        ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF
        u.SetWindowLongW(hwnd, GWL_STYLE, _signed(framed_style(style) & 0xFFFFFFFF))
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, _signed(framed_exstyle(ex)))
        _set_owner(hwnd, owner)
        x, y, w, h = _client_rect_on_screen(owner)
        u.SetWindowPos(hwnd, 0, x, y, w, h, SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER)
        # Keyboard input goes to the stream; controllers work either way.
        u.SetForegroundWindow(hwnd)
        if self.on_attached:
            try:
                self.on_attached()
            except Exception:
                pass

    def _find(self, root_pid: int) -> int | None:
        pids = {root_pid}
        try:
            import psutil

            pids |= {c.pid for c in psutil.Process(root_pid).children(recursive=True)}
        except Exception:
            pass
        return pick_stream_window(_windows_of(pids))


# ---- Win32 -------------------------------------------------------------------
_u32 = None


def _user32():
    global _u32
    if _u32 is None:
        import ctypes
        from ctypes import wintypes

        u = ctypes.WinDLL("user32", use_last_error=True)
        u.GetWindowLongW.restype = ctypes.c_long
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.SetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.IsWindow.argtypes = [wintypes.HWND]
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
        u.GetWindow.restype = wintypes.HWND
        if hasattr(u, "SetWindowLongPtrW"):
            u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
            u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        _u32 = u
    return _u32


def _signed(v: int) -> int:
    return v - (1 << 32) if v & 0x80000000 else v


def _set_owner(hwnd: int, owner: int) -> None:
    u = _user32()
    if hasattr(u, "SetWindowLongPtrW"):
        u.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, owner)
    else:  # 32-bit
        u.SetWindowLongW(hwnd, GWLP_HWNDPARENT, owner)


def _client_rect_on_screen(hwnd: int) -> tuple[int, int, int, int]:
    import ctypes
    from ctypes import wintypes

    u = _user32()
    r = wintypes.RECT()
    u.GetClientRect(hwnd, ctypes.byref(r))
    p = wintypes.POINT(0, 0)
    u.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, r.right - r.left, r.bottom - r.top


def _enum(pids: set[int]):
    import ctypes
    from ctypes import wintypes

    u = _user32()
    out = []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(hwnd):
            out.append(hwnd)
        return True

    u.EnumWindows(PROC(cb), 0)
    return out


def _windows_of(pids: set[int]) -> list[tuple[int, int, int]]:
    import ctypes
    from ctypes import wintypes

    u = _user32()
    res = []
    for hwnd in _enum(pids):
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        res.append((hwnd, r.right - r.left, r.bottom - r.top))
    return res


def _find_window(pid: int, title: str) -> int | None:
    import ctypes

    u = _user32()
    for hwnd in _enum({pid}):
        buf = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, buf, 256)
        if buf.value == title:
            return hwnd
    return None
