"""Cheap, read-only signals about a running stream, polled by the watchdog.

* AdapterTraffic: bytes received by the network adapter that routes to the
  console (psutil.net_io_counters). While a stream runs, PS5 video is by far
  the largest inbound flow, so when this flat-lines the UDP stream has
  stalled. It needs no admin rights and costs microseconds per poll.

  Why not the chiaki-ng process's own I/O counters? CI on Windows showed they
  do not include Winsock receive traffic, and on Linux read_chars skips recv()
  as well, so they never see the video. Per-process UDP byte counts would
  need ETW (admin) or packet capture.

  Known limit: a large unrelated download on the same adapter can keep the
  counter above the stall threshold, so a stall during it is noticed late.
  That errs toward *not* restarting a healthy stream.

* is_hung: Windows marks a window "Not responding" when its thread stops
  pumping messages for ~5s (IsHungAppWindow). That catches a frozen decoder or
  renderer without touching the stream itself.
"""

from __future__ import annotations

import sys

try:
    import psutil
except ImportError:  # pragma: no cover - psutil is a hard dependency in practice
    psutil = None


class AdapterTraffic:
    """Callable returning cumulative bytes received on the adapter toward `host`."""

    def __init__(self, host: str):
        from .network import interface_for

        self.host = host
        self.iface = interface_for(host)

    def __call__(self) -> int | None:
        if psutil is None:
            return None
        try:
            counters = psutil.net_io_counters(pernic=True)
        except Exception:
            return None
        if self.iface and self.iface in counters:
            return counters[self.iface].bytes_recv
        # Adapter unknown or renamed (e.g. Wi-Fi reconnect): fall back to all adapters.
        return sum(c.bytes_recv for c in counters.values())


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
