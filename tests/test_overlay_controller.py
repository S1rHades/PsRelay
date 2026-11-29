"""Who gets the controller when the Control Center closes."""

from types import SimpleNamespace

import sys
import types

try:
    import webview  # noqa: F401
except ImportError:  # CI without a GUI toolkit: these tests never touch the GUI
    sys.modules["webview"] = types.SimpleNamespace(screens=[], windows=[])

from psrelay.core.watchdog import State  # noqa: E402
from psrelay.ui.app import Shell  # noqa: E402


def make_shell(state):
    sh = Shell.__new__(Shell)
    sh.overlay_open = True
    sh.gamepad = SimpleNamespace(streaming=False)
    sh.overlay = SimpleNamespace(hide=lambda: None)
    sh.embed = None
    wd = SimpleNamespace(status=SimpleNamespace(state=state), handle=None)
    from psrelay.core.runner import StreamSession
    s = StreamSession.__new__(StreamSession)
    s.watchdog = wd
    sh.session = s
    return sh


def test_closing_the_control_center_while_streaming_hands_the_pad_back_to_the_engine():
    sh = make_shell(State.STREAMING)
    sh.hide_overlay()
    assert sh.gamepad.streaming is True


def test_closing_it_during_a_reconnect_keeps_the_pad_on_the_reconnecting_screen():
    sh = make_shell(State.RECOVERING)
    sh.hide_overlay()
    assert sh.gamepad.streaming is False
