"""v2.10: one focus, fewer generated-UI tells (13 Dec menu review, phase 2a)."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"
CSS = (WEB / "style.css").read_text(encoding="utf-8")
APP = (WEB / "app.js").read_text(encoding="utf-8")


def test_only_the_focused_button_is_white():
    assert ".btn.focused { background: #ffffff;" in CSS
    primary = re.search(r"\.btn\.primary \{([^}]*)\}", CSS).group(1)
    assert "#fff" not in primary


def test_no_tracked_capitals_or_dashed_edges():
    assert "text-transform: uppercase" not in CSS and "text-transform:uppercase" not in APP
    dashed = [ln for ln in CSS.splitlines() if "dashed" in ln]
    assert all(".k-aim" in ln or "the relay link" in ln for ln in dashed), dashed  # only the PS5-aim line and (v2.13) the relay link


def test_remove_is_last_and_icons_are_drawn():
    i = APP.index('id="opt-connect"')
    assert APP.index('id="opt-cancel"', i) < APP.index('id="opt-remove"', i)
    assert "\\u2699" not in APP and "const STEP_ICON = [" in APP and "svgI(" in APP


def test_game_tiles_scale_instead_of_resizing():
    tile = re.search(r"\n\.g-tile \{([^}]*)\}", CSS).group(1)
    assert "transition: transform" in tile and "transition: width" not in tile
