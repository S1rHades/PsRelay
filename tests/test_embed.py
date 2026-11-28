"""The in-app stream window (Win32 parts are exercised on Windows only)."""

from psrelay.core import embed


def test_framed_window_has_no_caption_border_or_taskbar_button():
    style = 0x14CF0000  # WS_OVERLAPPEDWINDOW | WS_VISIBLE | WS_CLIPCHILDREN
    s = embed.framed_style(style)
    assert not s & embed.WS_CAPTION and not s & embed.WS_THICKFRAME and not s & embed.WS_SYSMENU
    assert s & embed.WS_POPUP and s & embed.WS_VISIBLE
    assert not embed.framed_exstyle(embed.WS_EX_APPWINDOW | 0x8) & embed.WS_EX_APPWINDOW


def test_stream_window_is_the_largest_real_window_not_the_stats_overlay():
    assert embed.pick_stream_window([(1, 300, 90), (2, 1280, 720), (3, 640, 360)]) == 2
    assert embed.pick_stream_window([(1, 300, 90)]) is None
    assert embed.pick_stream_window([]) is None


import subprocess
import sys
import time

import pytest

WIN = pytest.mark.skipif(sys.platform != "win32", reason="Win32 windows")

TK = """
import sys, tkinter as tk
r = tk.Tk(); r.title(sys.argv[1]); r.geometry(sys.argv[2]); r.configure(bg=sys.argv[3]); r.mainloop()
"""


@WIN
def test_real_window_is_framed_into_the_owner():
    pytest.importorskip("tkinter")
    owner = subprocess.Popen([sys.executable, "-c", TK, "PSRelayEmbedOwner", "900x500+120+120", "black"])
    child = subprocess.Popen([sys.executable, "-c", TK, "fake chiaki-ng", "640x400+300+300", "blue"])
    try:
        e = embed.Embedder(owner_title="PSRelayEmbedOwner", owner_pid=owner.pid)
        time.sleep(1.5)  # let both windows open
        e.watch(lambda: child.pid, timeout_s=15)
        end = time.time() + 15
        while not e.attached and time.time() < end:
            time.sleep(0.1)
        assert e.attached, "stream window not found"
        time.sleep(0.6)
        u = embed._user32()
        style = u.GetWindowLongW(e.hwnd, embed.GWL_STYLE) & 0xFFFFFFFF
        assert not style & embed.WS_CAPTION and not style & embed.WS_THICKFRAME
        assert u.GetWindow(e.hwnd, 4) == e.owner  # GW_OWNER: moves/minimises with PSRelay
        import ctypes
        from ctypes import wintypes

        r = wintypes.RECT()
        u.GetWindowRect(e.hwnd, ctypes.byref(r))
        assert (r.left, r.top, r.right - r.left, r.bottom - r.top) == embed._client_rect_on_screen(e.owner)
        # The owner moves: the stream follows.
        u.SetWindowPos(e.owner, 0, 200, 160, 1000, 600, embed.SWP_NOZORDER | embed.SWP_NOACTIVATE)
        time.sleep(0.3)
        assert e.place()
        u.GetWindowRect(e.hwnd, ctypes.byref(r))
        assert (r.left, r.top, r.right - r.left, r.bottom - r.top) == embed._client_rect_on_screen(e.owner)
    finally:
        e.stop()
        child.kill(); owner.kill()
