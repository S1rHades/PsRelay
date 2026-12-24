"""v2.39: the visual bugs found by checking every menu after v2.38. tests/ui/screens.js checks the ring and the rows on screen."""

import re
from pathlib import Path

from psrelay.core.config import AppConfig

WEB = Path(__file__).resolve().parent.parent / "psrelay" / "ui" / "web"
AMBIENT, APP, NAV, MOTION, MOMENTS, CSS = (
    (WEB / f).read_text(encoding="utf-8") for f in ("ambient.js", "app.js", "nav.js", "motion.js", "moments.js", "style.css"))


def test_the_ring_takes_its_items_corners():
    assert "border-radius: var(--ring-r, inherit)" in CSS and "--ring-r" in NAV


def test_only_psrelays_own_switch_stops_the_menus():
    # The system's choice is the first value of the switch. With a second rule
    # in the style sheet the opening S never left.
    assert AppConfig().reduce_motion is None
    assert "prefers-reduced-motion" not in CSS + AMBIENT + MOTION + MOMENTS
    assert "prefers-reduced-motion" in APP and "reduce_motion == null" in APP


def test_the_drawn_backgrounds_are_dim_until_the_light_shows_them():
    # Chip, Joystick and Coil were drawn fully lit, so their moving light hardly showed.
    assert float(re.search(r"DIM = ([\d.]+)", AMBIENT).group(1)) <= 0.6
    assert AMBIENT.count("show(") >= 5


def test_a_button_hint_leaves_no_copy_behind():
    assert "hint-copy" not in MOTION + CSS


def test_a_page_covers_what_is_behind_it():
    assert "body:has(#modal-map.show)" in CSS and "body:has(#modal-ps5s.show) .hero-say" in CSS
