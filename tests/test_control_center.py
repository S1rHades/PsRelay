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
    subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-Werror", "-o", str(exe), str(ROOT / "tests" / "cc_harness.c"), "-lm"], check=True)
    return str(exe)


def layout(h, w, ht, focus=None, adjusting=0, end_armed=0, pending=0, family=0, end_pick=0):
    args = [h, "layout", str(w), str(ht)]
    if focus is not None:
        args += [str(focus), str(adjusting), str(end_armed), str(pending), str(family), str(end_pick)]
    return [json.loads(x) for x in subprocess.run(args, capture_output=True, text=True, check=True).stdout.splitlines()]


def keys(h, seq, bitrate=None):
    out = subprocess.run([h, "keys", seq] + ([str(bitrate)] if bitrate else []), capture_output=True, text=True, check=True).stdout.splitlines()
    return [dict(kv.split("=") for kv in line.split()[1:]) for line in out]


@pytest.mark.parametrize("asking", [0, 1])
@pytest.mark.parametrize("size", [(1920, 1200), (1920, 1080), (1366, 768), (1280, 800), (2560, 1440), (3440, 1440), (1024, 768)])
def test_everything_fits_on_screen(harness, size, asking):
    w, h = size
    items = layout(harness, w, h, focus=4, end_armed=asking)
    for d in items:
        x, y = d["x"], d["y"]
        ww, hh = d.get("w", 0), d.get("h", 0)
        pad = (d.get("stroke", 0) if d.get("kind") == 1 else 0) + 6
        assert -pad <= x and x + ww <= w + pad, d
        assert -pad <= y and y + hh <= h + pad, d
        if d.get("kind") == 2:  # text: its top must leave room for the text itself
            assert y + d["size"] * 1.3 <= h, d


def test_controller_moves_between_rows_and_adjusts_cards(harness):
    s = keys(harness, "up right right cross right right cross right right right right cross circle")
    assert s[0]["focus"] == "0"                         # Up from Resume: the Volume card
    assert s[3]["adjusting"] == "1"                     # Cross on Bitrate: adjust mode
    assert [x["bitrate"] for x in s[4:6]] == ["35", "40"]
    assert s[4]["what"] == "5"                          # a setting changed
    assert s[6]["adjusting"] == "0" and s[6]["focus"] == "5"   # Cross again: done, on Reconnect
    assert s[10]["focus"] == "9" and s[11]["fullscreen"] == "1"
    assert s[12]["what"] == "2"                         # Circle closes


def test_circle_while_adjusting_only_leaves_adjust_mode(harness):
    s = keys(harness, "up cross circle circle")
    assert s[2]["what"] == "1" and s[2]["adjusting"] == "0"
    assert s[3]["what"] == "2"


def test_options_closes_and_end_stream_asks_first(harness):
    assert keys(harness, "options")[0]["what"] == "2"
    s = keys(harness, "right right right right right right right cross right cross")
    assert s[-3]["focus"] == "11" and s[-3]["what"] == "1" and s[-3]["end_armed"] == "1"  # "End the stream?"
    assert s[-2]["end_pick"] == "1" and s[-1]["what"] == "4"                              # picked, and it ends


def test_anything_else_cancels_end_stream(harness):
    end = "right " * 7
    s = keys(harness, end + "cross cross")
    assert s[-1]["what"] == "1" and s[-1]["end_armed"] == "0"   # v2.36: Cross twice keeps playing, never ends
    s = keys(harness, end + "cross circle")
    assert s[-1]["what"] == "1" and s[-1]["end_armed"] == "0"   # Circle only cancels; the menu stays
    s = keys(harness, end + "cross right left cross")
    assert s[-1]["what"] == "1" and s[-1]["end_armed"] == "0"   # back on Keep playing
    s = keys(harness, end + "cross up down")
    assert s[-1]["end_armed"] == "1" and s[-1]["end_pick"] == "0" and s[-1]["focus"] == "11"  # the dialog holds the focus
    s = keys(harness, end + "cross right circle cross")
    assert s[-1]["end_armed"] == "1" and s[-1]["end_pick"] == "0"  # asked again: on Keep playing again
    s = keys(harness, end + "cross options")
    assert s[-1]["what"] == "2" and s[-1]["end_armed"] == "0"


def test_down_from_a_card_never_lands_on_end_stream(harness):
    # Cards: 0 Volume, 1 FSR, 2 Bitrate, 3 Picture. Buttons: 4 Resume, 5 Reconnect, 7 Wi-Fi, 9 Full screen.
    # Straight down, except that Bitrate and Picture go to Reconnect (it applies them).
    downs = {"": "4", "right ": "6", "right right ": "5", "right right right ": "5"}
    for path, want in downs.items():
        s = keys(harness, "up " + path + "down")
        assert s[-1]["focus"] == want, (path, s[-1])


def test_bitrate_change_leads_to_reconnect(harness):
    s = keys(harness, "up right right cross right cross cross")
    assert s[4]["apply_pending"] == "1"
    assert s[5]["focus"] == "5" and s[5]["adjusting"] == "0"   # Done: straight to Reconnect
    assert s[6]["what"] == "3"                                 # and Cross reconnects
    # No change: Cross just finishes adjusting, focus stays.
    s = keys(harness, "up right right cross cross")
    assert s[-1]["focus"] == "2" and s[-1]["apply_pending"] == "0"


def texts(items):
    return [d["text"] for d in items if d.get("kind") == 2]


def test_captions_say_what_to_do(harness):
    t = texts(layout(harness, 1920, 1080, focus=2, pending=1))
    assert t.count("Reconnect to apply") == 1 and "Bitrate limit" not in t   # Bitrate waits and says so in its caption
    assert "Apply now" in t and "Reconnect" not in t                     # v1.88: the button says it too
    assert "Apply now" not in texts(layout(harness, 1920, 1080, focus=2))
    t = texts(layout(harness, 1920, 1080, focus=11, end_armed=1))
    assert "End the stream?" in t and "48 minutes so far. Your PS5 stays on." in t
    assert t.count("Keep playing") == 2 and "End stream" in t           # the button and the Circle hint
    assert "Volume" not in t and "Resume" not in t                       # the question has the screen to itself
    t = texts(layout(harness, 1920, 1080, focus=4))
    assert "Overlay" in t and "Top" in t                                # v1.92: the state on its own line


@pytest.mark.parametrize("family,ok,back", [(1, "A", "B"), (2, "A", "B"), (3, "B", "A")])
def test_button_hints_match_the_controller(harness, family, ok, back):
    items = layout(harness, 1920, 1080, focus=4, family=family)
    t = texts(items)
    assert t[t.index("Select") - 1] == ok and t[t.index("Back to the game") - 1] == back


def test_bigger_text_doesnt_collide(harness):
    """Round-button labels at their widest (focused, bold) stay clear of their
    neighbours, estimating 0.56 em per character."""
    items = layout(harness, 1920, 1080, focus=8)
    labels = [d for d in items if d.get("kind") == 2 and abs(d["y"] - 912) < 4]
    assert len(labels) == 8
    spans = sorted((d["x"] - len(d["text"]) * d["size"] * 0.28, d["x"] + len(d["text"]) * d["size"] * 0.28) for d in labels)
    for a, b in zip(spans, spans[1:]):
        assert a[1] < b[0], (a, b)


def test_mic_button_sits_before_end_stream(harness):
    # Right from Full screen: Mic, then End stream. Cross on Mic asks the
    # engine (what=5); the engine shows the result when the mic is open.
    s = keys(harness, "right right right right right right cross")
    assert s[5]["focus"] == "10" and s[6]["what"] == "5" and s[6]["item"] == "10"
    t = texts(layout(harness, 1920, 1080, focus=10))
    assert "Microphone" in t and "Muted" in t
    assert click(harness, 1920, 1080, 1520, 862)["what"] == "5"
    # Mic sits under the last tile (Picture); down from Picture goes to Reconnect, which applies it.
    s = keys(harness, "right right right right right right up down")
    assert s[-2]["focus"] == "3" and s[-1]["focus"] == "5"


def test_values_stay_in_range(harness):
    s = keys(harness, "up cross " + "left " * 25)
    assert s[-1]["volume"] == "0"
    s = keys(harness, "up right cross " + "right " * 10)
    assert s[-1]["fsr"] == "0"  # strongest
    s = keys(harness, "up right right right cross " + "right " * 6)
    assert s[-1]["picture"] == "5"  # 2K 60, the last option (v1.91: 4K removed)


def click(h, w, ht, x, y):
    out = subprocess.run([h, "click", str(w), str(ht), str(x), str(y)], capture_output=True, text=True, check=True).stdout
    return dict(kv.split("=") for kv in out.split())


def test_mouse_click_outside_closes_inside_acts(harness):
    assert click(harness, 1920, 1080, 960, 250)["what"] == "2"      # the dimmed game area
    assert click(harness, 1920, 1080, 960, 100)["what"] == "0"      # the header is part of the menu
    assert click(harness, 1920, 1080, 960, 560)["what"] == "0"      # so are the live tiles
    step = click(harness, 1920, 1080, 1000 + 358 * 4.5 / 12, 766)    # Bitrate's 5th of 12 steps: 35 Mbps
    assert step["what"] == "5" and step["bitrate"] == "35"
    vol = click(harness, 1920, 1080, 126 + 358 * 0.8, 766)          # 80% along the volume bar
    assert vol["volume"] == "80"
    end = click(harness, 1920, 1080, 1745, 862)                     # End stream: asks first
    assert end["what"] == "1" and end["end_armed"] == "1"
    assert subprocess.run([harness, "click", "1920", "1080", "1745", "862", "twice"], capture_output=True,
                          text=True, check=True).stdout.startswith("what=1")   # the same spot is outside the dialog: keeps playing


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


def test_live_tiles_show_the_last_minute(harness):
    """v2.26: one line says how the stream is going; four numbers under it, each with its last minute."""
    t = texts(layout(harness, 1920, 1080, focus=4))
    assert "Smooth" in t and "2 frames lost in the last minute" in t
    assert all(x in t for x in ("Frame rate", "59.8", "Delay", "94", "Bitrate", "10.8", "Frames lost", "in a minute"))


def test_live_tiles_are_not_focus_stops(harness):
    # Up from the settings tiles stays on them: there are still 12 stops.
    s = keys(harness, "up up up")
    assert all(x["focus"] == "0" for x in s)


def test_draw_list_leaves_headroom(harness):
    # v2.13: cc_add() drops shapes past CC_MAX_DRAW (640) without a word, so
    # keep the fullest layout (live tiles with a minute of history) well under it.
    items = [d for d in layout(harness, 1920, 1080, focus=4) if "kind" in d]
    assert len(items) <= 560, len(items)


def test_header_shows_the_controllers_battery_in_lights_and_words(harness):
    """v2.36: a level, not a made-up percentage, and never by colour alone."""
    t = texts(layout(harness, 1920, 1080, focus=4))
    assert "DualSense" in t and "Half" in t and not any("%" in x and x != "60%" for x in t)


def small(h, *args):
    out = subprocess.run([h, "small", *(str(a) for a in args)], capture_output=True, text=True, check=True).stdout.splitlines()
    return json.loads(out[0])["canvas"], [json.loads(x) for x in out[1:]]


@pytest.mark.parametrize("what", [("top", 0), ("top", 1), ("side", 0), ("side", 1), ("battery", 0), ("battery", 1), ("weak", 0)])
@pytest.mark.parametrize("scale", [0.8, 1, 1.11, 2])
def test_small_things_over_the_game_fit_their_pictures(harness, what, scale):
    (w, h), items = small(harness, *what, scale)
    for d in items:
        grow = d["stroke"] if d["kind"] == 1 else 0
        assert d["x"] - grow >= -1 and d["y"] - grow >= -1, d
        assert d["x"] + d["w"] + grow <= w + 1 and d["y"] + d["h"] + grow <= h + 1, d
        if d["kind"] == 2:
            width = len(d["text"]) * d["size"] * 0.56
            left = d["x"] - (0, width / 2, width)[d["align"]]
            assert left >= 0 and left + width <= w and d["y"] + d["size"] * 1.33 <= h, d


def test_overlay_says_a_weak_connection_in_words(harness):
    assert "Weak" not in texts(small(harness, "top", 0)[1]) and "Weak" in texts(small(harness, "top", 1)[1])
    t = texts(small(harness, "top", 0)[1])
    assert "1.8" in t and "of 39 Mbps" in t   # v1.88: next to what the PS5 aims for, so a still scene doesn't read as a cut
    assert "Good" in texts(small(harness, "side", 0)[1]) and "Weak" in texts(small(harness, "side", 1)[1])


@pytest.mark.parametrize("seconds,weak", [("0", 0), ("1", 0), ("11", 1), ("1000000001", 1), ("10000000001", 0)])
def test_weak_means_frames_lost_in_two_of_the_last_ten_seconds(harness, seconds, weak):
    assert subprocess.run([harness, "is-weak", seconds], capture_output=True, text=True, check=True).stdout.strip() == str(weak)


def opened(h, *args):
    out = subprocess.run([h, "open", *args], capture_output=True, text=True, check=True).stdout.splitlines()
    return dict(kv.split("=") for kv in out[0].split()), [json.loads(x) for x in out[1:]]


def test_a_stream_that_breaks_up_opens_on_a_lower_bitrate(harness):
    """v2.26: frames lost in several seconds of the last minute: the menu opens on
    Bitrate with the next lower step ready, and Cross applies it and reconnects."""
    s, t = opened(harness)
    assert s["focus"] == "4" and s["fix"] == "0"              # smooth: on Resume, as always
    s, t = opened(harness, "lossy")
    assert s == {"focus": "2", "fix": "25", "what": "3", "bitrate": "25"}
    assert "Breaking up" in t and "30 to 25 Mbps" in t and "Lower and reconnect" in t
    assert "12 frames lost. A lower bitrate should steady it" in t
    s, t = opened(harness, "lossy", "15")                     # nothing lower to offer
    assert s["focus"] == "4" and s["fix"] == "0" and "12 frames lost" in t


def test_bitrate_steps_match_settings():
    """v2.25: the Control Center, Settings (both apps) and config.py offer the
    same Bitrate steps, up to 100 Mbps."""
    import re
    from psrelay.core.config import BITRATE_STEPS

    c = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")
    m = re.search(r"cc_bitrates\[\] = \{([^}]*)\}", c)
    assert m and tuple(int(x) for x in m.group(1).split(",")) == BITRATE_STEPS
    js = (ROOT / "psrelay" / "ui" / "web" / "app.js").read_text(encoding="utf-8")
    m = re.search(r"const BITRATE_STEPS = \[([^\]]*)\]", js)
    assert m and tuple(int(x) for x in m.group(1).split(",")) == BITRATE_STEPS
    kt = (ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki" / "home" / "PsrApi.kt").read_text(encoding="utf-8")
    assert "coerceIn(15, 50)" not in kt and kt.count("coerceIn(15, 100)") == 3


def test_bitrate_steps_up_to_100_and_back(harness):
    """v2.25: right from 50 goes to 60, 70, 80 and 100, and stops there; left comes back down."""
    s = keys(harness, "up right right cross" + " right" * 9 + " left")
    assert [x["bitrate"] for x in s[4:13]] == ["35", "40", "45", "50", "60", "70", "80", "100", "100"]
    assert s[13]["bitrate"] == "80"


def test_bitrate_between_choices_steps_to_the_next_one(harness):
    """v2.25 review: auto bitrate can leave the rate between two choices;
    Left and Right go to the next choice below or above it, never skipping one."""
    assert [x["bitrate"] for x in keys(harness, "up right right cross left", 65)][-1:] == ["60"]
    assert [x["bitrate"] for x in keys(harness, "up right right cross right", 65)][-1:] == ["70"]
    assert [x["bitrate"] for x in keys(harness, "up right right cross left", 95)][-1:] == ["80"]
    assert [x["bitrate"] for x in keys(harness, "up right right cross right", 95)][-1:] == ["100"]
    assert [x["bitrate"] for x in keys(harness, "up right right cross left", 15)][-1:] == ["15"]


def mouse(h, seq, **env):
    out = subprocess.run([h, "mouse", "1920", "1080", seq], capture_output=True, text=True, check=True, env=env or None).stdout.splitlines()
    return [dict(kv.split("=") for kv in line.split()[1:]) for line in out]


def test_mouse_takes_the_menu_and_a_key_gives_it_back(harness):
    # v2.48: Volume is at (300, 720). A nudge isn't the mouse; a real move is, and lights what it's on.
    s = mouse(harness, "move 300 720 move 305 720 move 330 720 move 900 250 key cross 0 key cross 0")
    assert [x["mouse"] for x in s] == ["0", "0", "1", "1", "0", "0"]
    assert s[1]["focus"] != "0" and s[2]["focus"] == "0" and s[2]["hot"] == "1"
    assert s[3]["hot"] == "0"                                    # over the game nothing is lit
    assert s[4]["what"] == "1"                                   # the first press only shows the ring
    # Circle still goes back at once.
    assert mouse(harness, "move 300 720 move 330 720 key circle 0")[-1]["what"] == "2"


def test_mouse_drags_a_slider_and_tells_the_engine_once(harness):
    at = lambda f: 126 + 358 * f
    s = mouse(harness, f"down {at(.2)} 766 move {at(.5)} 900 move {at(.9)} 100 up 0 0 move {at(.1)} 766 up 0 0")
    assert [x["volume"] for x in s] == ["20", "50", "90", "90", "90", "90"]
    assert [x["what"] for x in s][:4] == ["5", "1", "1", "5"]    # set on the click, drawn on the way, set on letting go
    assert s[-1]["what"] == "0"
    s = mouse(harness, f"down {at(.2)} 766 up 0 0")
    assert s[-1]["what"] == "0"                                  # a plain click isn't told twice
    s = mouse(harness, f"down {at(.2)} 766 move {at(.5)} 766 key up 0 up 0 0")
    assert (s[-1]["what"], s[-1]["volume"]) == ("5", "50")       # a key on the way doesn't lose it


def test_mouse_cross_closes_without_choosing(harness):
    import os
    assert mouse(harness, "move 10 10 move 1000 400 down 1800 78")[-1]["what"] == "2"
    s = mouse(harness, "move 10 10 move 1000 400 down 1745 862 down 1800 78")
    assert s[-2]["end_armed"] == "1" and s[-1]["end_armed"] == "0" and s[-1]["what"] == "1"  # keeps playing
    env = dict(os.environ, CC_SLOTS="quality,wifi,recovery,fullscreen,mic")
    x = next(d["x"] + d["w"] / 2 for d in _hits(harness, env) if d["hit"] == 15)
    s = mouse(harness, f"move 10 10 move 1000 400 down {x} 862 down 1800 78", **env)
    assert s[-2]["quality_open"] == "1" and s[-1]["quality_open"] == "0" and s[-1]["what"] == "1"


def _hits(h, env):
    out = subprocess.run([h, "layout", "1920", "1080", "4"], capture_output=True, text=True, check=True, env=env).stdout
    return [d for d in map(json.loads, out.splitlines()) if "hit" in d]


@pytest.mark.parametrize("extra", [{}, {"CC_QUALITY_OPEN": "1"}, {"armed": 1}])
def test_mouse_has_no_hints_and_no_ring(harness, extra):
    import os
    env = {k: v for k, v in extra.items() if k != "armed"}
    args = [harness, "layout", "1920", "1080", "0", "0", str(extra.get("armed", 0))]
    run = lambda **e: [json.loads(x) for x in subprocess.run(args, capture_output=True, text=True, check=True, env={**os.environ, **env, **e}).stdout.splitlines()]
    pad, mouse_ = run(), run(CC_MOUSE="1")
    hints = {"Select", "Back to the game", "Keep playing", "Back", "Keep", "Change and reconnect"}
    low = lambda items: {d["text"] for d in items if d.get("text") in hints and d["y"] > 1000}
    assert low(pad) and not low(mouse_)
    assert any(d.get("part") == 9 for d in mouse_) and not any(d.get("part") == 9 for d in pad)
