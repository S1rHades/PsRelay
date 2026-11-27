"""Cheap, read-only signals about the chiaki-ng process, polled by the watchdog.

* inbound_bytes: on Windows, a process's I/O counters include socket traffic,
  so read_bytes + other_bytes rises steadily while video packets arrive. When
  it flat-lines, the UDP stream has stalled, even though the process is alive.
* is_hung: Windows marks a window "Not responding" when its thread stops
  pumping messages for ~5s (IsHungAppWindow). That catches a frozen decoder or
  renderer without touching the stream itself.

Each call costs microseconds, so polling at 2 Hz never competes with decoding.
"""

from __future__ import annotations

import sys

try:
    import psutil
except ImportError:  # pragma: no cover - psutil is a hard dependency in practice
    psutil = None


class ProcessProbe:
    def __init__(self, pid: int):
        self.pid = pid
        self._proc = psutil.Process(pid) if psutil else None

    def _tree(self):
        if self._proc is None:
            return []
        try:
            return [self._proc] + self._proc.children(recursive=True)
        except psutil.Error:
            return [self._proc]

    def inbound_bytes(self) -> int | None:
        if self._proc is None:
            return None
        total = 0
        for p in self._tree():
            try:
                io = p.io_counters()
            except (psutil.Error, AttributeError):
                continue
            total += getattr(io, "read_bytes", 0) + getattr(io, "other_bytes", 0)
            if sys.platform != "win32":
                # On Linux read_bytes is disk-only; read_chars includes sockets.
                total += getattr(io, "read_chars", 0)
        return total

    def is_hung(self) -> bool:
        if sys.platform != "win32":
            return False
        return any(_is_hung_app_window(hwnd) for hwnd in _windows_for_pids({p.pid for p in self._tree()}))


def _windows_for_pids(pids: set[int]) -> list[int]:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[int] = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                found.append(hwnd)
        return True

    user32.EnumWindows(proto(cb), 0)
    return found


def _is_hung_app_window(hwnd: int) -> bool:
    import ctypes

    return bool(ctypes.windll.user32.IsHungAppWindow(hwnd))
