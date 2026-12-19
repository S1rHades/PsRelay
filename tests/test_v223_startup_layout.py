"""v2.23: the controller works from the start; small windows and the game row."""

import inspect
import queue
import re
import sys
import threading
import types
from pathlib import Path
from types import SimpleNamespace

try:
    import webview  # noqa: F401
except ImportError:  # CI without a GUI toolkit
    sys.modules["webview"] = types.SimpleNamespace(screens=[], windows=[])

from psrelay.ui.app import Shell  # noqa: E402

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"
CSS = (WEB / "style.css").read_text(encoding="utf-8")
APP = (WEB / "app.js").read_text(encoding="utf-8")


def test_reader_starts_with_the_window_not_after_the_page():
    init = inspect.getsource(Shell.__init__)
    after = inspect.getsource(Shell._after_load)
    assert "self._start_gamepad()" in init
    assert "Gamepad(" not in after and "_start_gamepad" not in after


def _shell():
    sh = Shell.__new__(Shell)
    sh.session = None
    sh._page_ready = threading.Event()
    sh._nav_q = queue.SimpleQueue()
    sh.main = SimpleNamespace(evaluate_js=lambda js: (_ for _ in ()).throw(AssertionError("the reader must not call the page")))
    return sh


def test_presses_before_the_page_is_ready_are_dropped_then_queued():
    sh = _shell()
    sh._on_action("cross")
    sh._on_controller({"connected": True, "name": "DualSense"})
    assert sh._nav_q.empty()
    sh._page_ready.set()
    sh._on_action("right")
    sh._on_controller({"connected": True, "name": "DualSense"})
    assert sh._nav_q.get_nowait() == {"type": "nav", "action": "right"}
    assert sh._nav_q.get_nowait()["type"] == "controller"


def test_page_load_pushes_a_pad_found_earlier():
    sh = _shell()
    sh.gamepad = SimpleNamespace(battery={"connected": True, "name": "DualSense", "family": "ps5"})
    sh.refresh_chiaki_async = lambda: None
    sh._report_last_update = lambda: None
    import psrelay.core.logupload as lu
    orig = lu.Uploader
    lu.Uploader = lambda **kw: SimpleNamespace(start=lambda: None)
    orig_timer = threading.Timer
    threading.Timer = lambda *a, **k: SimpleNamespace(start=lambda: None)
    try:
        sh._after_load()
    finally:
        lu.Uploader = orig
        threading.Timer = orig_timer
    assert sh._page_ready.is_set()
    assert sh._nav_q.get_nowait()["type"] == "controller"


def test_game_row_is_as_wide_as_the_screen_and_rows_measure_from_their_edge():
    assert re.search(r"\.hero-row \.actions \{[^}]*min-width: 0;[^}]*max-width: 100%", CSS)
    assert re.search(r"\.games \{[^}]*min-width: 0", CSS)
    assert "[data-scroll-row] { position: relative; }" in CSS
    assert "[data-scroll-col] { scroll-padding" in CSS


def test_art_panel_lives_in_the_home_screen_and_is_fitted():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    home = html[html.index('id="screen-consoles"'):html.index("</section>", html.index('id="screen-consoles"'))]
    assert 'id="game-bg"' in home
    assert "position: fixed" not in CSS[CSS.index("#game-bg {"):CSS.index("}", CSS.index("#game-bg {"))]
    assert "function fitArt()" in APP and 'classList.toggle("lifted"' in APP
