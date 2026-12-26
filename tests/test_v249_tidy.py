"""v2.49: the design review's picks that a later change could quietly undo."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP, CSS, CC = ((p).read_text(encoding="utf-8") for p in (WEB / "app.js", WEB / "style.css", ROOT / "engine" / "cc_layout.h"))


def test_only_the_ring_glows_in_the_control_center():
    ring = CC[CC.index("static void cc_focus_ring("):].split("\n}")[0]
    assert ring.count("cc_glow(") == 1 and CC.count("cc_glow(") == 2  # there, and where it is written


def test_the_control_center_never_warns_under_smooth():
    tiles = CC[CC.index("static void cc_live_tiles("):].split("\n}")[0]
    assert "bool warn = t[i].warn && bad;" in tiles and "t[i].warn ?" not in tiles


def test_a_resting_ps5_has_orange_lights():
    assert re.search(r"img\.rests[^{]*\{[^}]*filter", CSS)
    assert APP.count("rests(") == 3 and 'classList.toggle("rests"' in APP


def test_long_lists_share_one_mark():
    names = re.search(r'const LONG = "([^"]+)"', APP).group(1).split(", ")
    assert len(names) >= 6
    for name in names:
        assert re.search(r":is\([^)]*" + re.escape(name) + r"[^)]*\)", CSS), name


def test_the_dial_of_a_stream_holds_no_bars():
    assert 'dial(GRADE_BARS[g] / 4, gradeCls(g), "")' in APP
