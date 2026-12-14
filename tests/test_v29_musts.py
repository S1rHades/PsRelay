"""v2.9: the seven musts from the 13 Dec menu review (the layout and D-pad
parts are checked in a browser by tests/ui/screens.js)."""
from pathlib import Path

from psrelay.ui import app as ui_app

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"


class _Shell:
    def __init__(self):
        self.seen = []

    def _on_stream_event(self, evt):
        self.seen.append(evt)


def test_every_event_of_a_connect_carries_its_attempt_number():
    src = Path(ui_app.__file__).read_text(encoding="utf-8")
    # Api.connect passes the page's number on; Shell.connect stamps it.
    assert "def connect(self, index, game=None, attempt=0):" in src
    assert "def connect(self, index: int, game: dict | None = None, attempt: int = 0):" in src
    assert 'evt = {**evt, "attempt": _attempt}' in src


def test_the_page_drops_events_from_an_earlier_attempt():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert "const attempt = S.attempt = (S.attempt || 0) + 1;" in js
    assert "function stale(e) { return e.attempt != null ? e.attempt !== S.attempt" in js
    assert 'if (stale(e) || !conn.el.classList.contains("show")) break;' in js
    progress = js[js.index('case "watchdog":'):]
    assert progress.splitlines()[1].strip() == "if (stale(e)) break;"


def test_rows_remember_where_focus_left_them():
    nav = (WEB / "nav.js").read_text(encoding="utf-8")
    assert "function remember(layer, from, to)" in nav and "function recall(layer, cur, target, all)" in nav
    for row in ('data-mem="consoles"', 'data-mem="games"', 'data-mem="recent"'):
        assert row in (WEB / "index.html").read_text(encoding="utf-8") + (WEB / "app.js").read_text(encoding="utf-8")
    assert 'NAV.forget("games")' in (WEB / "app.js").read_text(encoding="utf-8")


def test_full_pages_pin_their_actions_and_fit_the_tv():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert ".modal.debrief .actions:last-child { position: sticky;" in css
    assert ".modal.launch.consent .actions { position: sticky;" in css
    assert "body.androidtv .modal.launch { justify-content: flex-start;" in css
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert "dotRing(420" not in js and "launchRing()" in js
    assert 'id="db-more-actions"' not in js  # Save report sits in the pinned row now
