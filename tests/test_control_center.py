"""The in-stream Control Center (engine/cc_layout.h): compiled on its own with
gcc and driven like the engine drives it."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    exe = tmp_path_factory.mktemp("cc") / "cch"
    subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-Werror", "-o", str(exe), str(ROOT / "tests" / "cc_harness.c")], check=True)
    return str(exe)


def layout(h, w, ht, focus=None):
    args = [h, "layout", str(w), str(ht)] + ([str(focus)] if focus is not None else [])
    return [json.loads(x) for x in subprocess.run(args, capture_output=True, text=True, check=True).stdout.splitlines()]


def keys(h, seq):
    out = subprocess.run([h, "keys", seq], capture_output=True, text=True, check=True).stdout.splitlines()
    return [dict(kv.split("=") for kv in line.split()[1:]) for line in out]


@pytest.mark.parametrize("size", [(1920, 1200), (1920, 1080), (1366, 768), (1280, 800), (2560, 1440), (3440, 1440), (1024, 768)])
def test_everything_fits_on_screen(harness, size):
    w, h = size
    items = layout(harness, w, h, focus=4)
    for d in items:
        x, y = d["x"], d["y"]
        ww, hh = d.get("w", 0), d.get("h", 0)
        pad = d.get("stroke", 0) + 6
        assert -pad <= x and x + ww <= w + pad, d
        assert -pad <= y and y + hh <= h + pad, d
        if d.get("kind") == 2:  # text: its top must leave room for the text itself
            assert y + d["size"] * 1.3 <= h, d


def test_controller_moves_between_rows_and_adjusts_cards(harness):
    s = keys(harness, "up right right cross right right cross down left cross circle")
    assert s[0]["focus"] == "0"                         # Up from Resume: the Volume card
    assert s[3]["adjusting"] == "1"                     # Cross on Bitrate: adjust mode
    assert [x["bitrate"] for x in s[4:6]] == ["35", "40"]
    assert s[4]["what"] == "5"                          # a setting changed
    assert s[6]["adjusting"] == "0"                     # Cross again: done
    assert s[8]["focus"] == "9" and s[9]["fullscreen"] == "1"
    assert s[10]["what"] == "2"                         # Circle closes


def test_circle_while_adjusting_only_leaves_adjust_mode(harness):
    s = keys(harness, "up cross circle circle")
    assert s[2]["what"] == "1" and s[2]["adjusting"] == "0"
    assert s[3]["what"] == "2"


def test_options_closes_and_end_stream_asks_to_end(harness):
    assert keys(harness, "options")[0]["what"] == "2"
    s = keys(harness, "right right right right right right cross")
    assert s[-1]["focus"] == "10" and s[-1]["what"] == "4"


def test_values_stay_in_range(harness):
    s = keys(harness, "up cross " + "left " * 25)
    assert s[-1]["volume"] == "0"
    s = keys(harness, "up right cross " + "right " * 10)
    assert s[-1]["fsr"] == "0"  # strongest
    s = keys(harness, "up right right right cross " + "right " * 6)
    assert s[-1]["picture"] == "7"  # 4K 60, the last option


def click(h, w, ht, x, y):
    out = subprocess.run([h, "click", str(w), str(ht), str(x), str(y)], capture_output=True, text=True, check=True).stdout
    return dict(kv.split("=") for kv in out.split())


def test_mouse_click_outside_closes_inside_acts(harness):
    assert click(harness, 1920, 1200, 960, 400)["what"] == "2"      # the dimmed game area
    assert click(harness, 1920, 1200, 960, 120)["what"] == "0"      # the header is part of the menu
    plus = click(harness, 1920, 1200, 1298, 832)                    # Bitrate's +
    assert plus["what"] == "5" and plus["bitrate"] == "35"
    vol = click(harness, 1920, 1200, 594 + 222 * 0.8, 829)          # 80% along the volume bar
    assert vol["volume"] == "80"
    assert click(harness, 1920, 1200, 1133, 968)["what"] == "4"     # End stream


def test_preview_renders(harness, tmp_path):
    pytest.importorskip("PIL")
    import importlib.util
    spec = importlib.util.spec_from_file_location("cc_preview", ROOT / "tests" / "cc_preview.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    if not Path(m.FONT).exists():
        pytest.skip("Inter font not installed")
    out = tmp_path / "cc.png"
    m.render(harness, 1366, 768, out, focus=1)
    assert out.stat().st_size > 10000
