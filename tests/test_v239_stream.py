"""v2.39 in a stream: the Control Center's new controls, what PSRelay does with
them, the overlay's choices, marks on the graph and the taskbar light."""

import re
import time
from pathlib import Path

import pytest

from psrelay.core import taskbar
from psrelay.core.config import CC_BUTTONS, OVERLAY_PLACES, QUALITIES, StreamSettings
from psrelay.core.engine import _stream_lines
from psrelay.core.report import StreamReport
from tests.test_control_center import harness, keys, layout, texts  # noqa: F401  (harness is a fixture)
from tests.test_overlay_controller import _cc_shell

ROOT = Path(__file__).resolve().parents[1]
CC = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")
C = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
WEB = ROOT / "psrelay" / "ui" / "web"


def test_the_lists_are_the_same_everywhere():
    assert tuple(re.findall(r'\{"(\w+)", CC_\w+\}', CC)) == CC_BUTTONS
    guides = (WEB / "guides.js").read_text(encoding="utf-8")
    assert tuple(re.findall(r"(\w+): \[", re.search(r"const CTRLS = \{(.*)\};", guides).group(1))) == CC_BUTTONS
    assert {n: int(m) for n, m in re.findall(r'\{"(\w+)", L"\w+", L"[^"]+", (\d+)\}', CC)} == {k: v[0] for k, v in QUALITIES.items()}
    app = (WEB / "app.js").read_text(encoding="utf-8")
    page = re.search(r"const v = \{ balanced: .*\}\[k\];", app).group(0)
    assert [int(x) for x in re.findall(r"bitrate_mbps: (\d+)", page)] == [v[0] for v in QUALITIES.values()]


def test_the_five_free_buttons(harness, monkeypatch):
    monkeypatch.setenv("CC_SLOTS", "output,nonsense,timer,output")
    t = texts(layout(harness, 1920, 1080, focus=4))
    names = [x for x in t if x in ("Resume", "Reconnect", "Sound", "Sleep timer", "Quality", "Overlay", "Mark this", "Microphone", "End stream")]
    assert names == ["Resume", "Reconnect", "Sound", "Sleep timer", "Quality", "Overlay", "Mark this", "End stream"]
    assert keys(harness, "right right right right right right right")[-1]["focus"] == "11"  # End stream stays last
    s = StreamSettings(cc_buttons="timer,x,timer,mic", overlay_show=99999, overlay_place="?", overlay_size=3).normalised()
    assert (s.cc_buttons, s.overlay_show, s.overlay_place, s.overlay_size) == ("timer,mic", 63, "usual", "normal")
    lines = _stream_lines(StreamSettings(overlay_show=33, overlay_place="br", overlay_size="large"))
    assert (lines["overlay_show"], lines["overlay_place"], lines["overlay_size"]) == (33, OVERLAY_PLACES.index("br"), "large")


def test_quality_in_one_press(harness, monkeypatch):
    monkeypatch.setenv("CC_SLOTS", "quality")
    s = keys(harness, "right right cross right right cross")
    assert s[2]["quality_open"] == "1" and s[2]["quality_pick"] == "1"  # 30 Mbps is nearest to High
    assert s[-1]["what"] == "3" and s[-1]["bitrate"] == "80" and s[-1]["quality_open"] == "0"  # Best, and reconnects
    assert keys(harness, "right right cross circle")[-1]["what"] == "1"  # Circle only closes the cards
    assert keys(harness, "right right cross cross", bitrate=40)[-1]["what"] == "1"  # the one it has: nothing to do


def test_sleep_timer_and_end_and_rest(harness, monkeypatch):
    monkeypatch.setenv("CC_SLOTS", "timer")
    assert [x["timer"] for x in keys(harness, "right right cross cross cross cross")[2:]] == ["30", "60", "90", "0"]
    end = "right " * 7
    assert keys(harness, end + "cross right right right cross")[-1]["what"] == "6"  # End and rest is the last button
    monkeypatch.setenv("CC_TIMER", "60")
    assert "Ends 23:30" in texts(layout(harness, 1920, 1080, focus=4))
    monkeypatch.setenv("CC_ASKING", "47")
    t = texts(layout(harness, 1920, 1080, focus=11, end_armed=1))
    assert "Still playing?" in t and "The sleep timer ends the stream in 47 seconds." in t
    monkeypatch.delenv("CC_ASKING")
    assert "Your PS5 goes into rest mode." in " ".join(texts(layout(harness, 1920, 1080, focus=11, end_armed=1, end_pick=2)))


def test_the_engine_never_ends_or_rests_without_an_answer_or_the_timer():
    assert C.count("chiaki_session_goto_bed(") == 1 and "if(a.what == CC_DO_REST)" in C
    poll = C[C.index("static void sleep_timer_poll"):C.index("// Controller (input thread) and keyboard (window thread).")]
    assert "left > 60" in poll and "cc.end_pick = 0;" in poll and "kept playing" in poll  # asks first, on Keep playing


@pytest.mark.parametrize("act,why", [("end", "End stream"), ("rest", "End and rest"), ("sleep", "Sleep timer")])
def test_what_psrelay_does_with_the_endings(tmp_path, monkeypatch, act, why):
    sh, sent, _ = _cc_shell(tmp_path, monkeypatch)
    ended = []
    monkeypatch.setattr(sh, "disconnect", ended.append)
    sh._cc_event("CCACT", [act])
    for _ in range(100):
        if ended:
            break
        time.sleep(0.01)
    assert ended == [f"Control Center: {why}"]


def test_what_psrelay_keeps(tmp_path, monkeypatch):
    sh, _, _ = _cc_shell(tmp_path, monkeypatch)
    sh._cc_event("CCSET", ["quality", "best"])
    st = sh.cfg.stream
    assert (st.bitrate_mbps, st.upscale, st.resolution, st.bitrate_auto) == (80, "fsr", 1080, True)
    sh._cc_event("CCSET", ["timer", "30"])
    assert sh.session.sleep_timer[0] == 30
    sh._cc_event("CCSET", ["timer", "0"])
    assert sh.session.sleep_timer is None
    sh._cc_event("CCSET", ["sound_output", "Headphones", "(USB", "Audio)"])
    assert sh.session.sound_output == "Headphones (USB Audio)"
    sh._cc_event("CCSET", ["sound_output", "default"])
    assert sh.session.sound_output == ""


def test_marks_reach_the_graph():
    r = StreamReport("PS5")
    r.first_frame = time.time() - 130
    r.stats, r.stat_times = [{"mbps": 20, "fps": 60}], [time.time()]
    r.feed_line("MARK")
    assert r.timeline()["marks"] and abs(r.timeline()["marks"][0] - 130) <= 1
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert 'class="mark"' in app and "You marked minute" in app


def test_the_taskbar_fills_and_empties():
    steps = ["a", "b", "c", "d"]
    assert taskbar.wanted({"type": "progress", "step": 0, "steps": steps}) == (taskbar.NORMAL, 25)
    assert taskbar.wanted({"type": "progress", "step": 3, "steps": steps}) == (taskbar.NONE, 0)
    assert taskbar.wanted({"type": "watchdog", "state": "failed"}) == (taskbar.NONE, 0)
    assert taskbar.wanted({"type": "watchdog", "state": "recovering"}) is None


@pytest.mark.parametrize("kind", ["hold", "blocked", "volume", "battery", "top", "side"])
@pytest.mark.parametrize("scale", ["0.8", "1", "2"])
def test_small_cards_hold_what_they_draw(harness, kind, scale, monkeypatch):
    import json
    import subprocess

    monkeypatch.setenv("CC_SHOW", "63")
    rows = [json.loads(x) for x in subprocess.run([harness, "small", kind, "1", scale], capture_output=True, text=True, check=True).stdout.splitlines()]
    w, h = rows[0]["canvas"]
    for d in rows[1:]:
        if d.get("kind") in (0, 1):
            assert d["x"] >= -1 and d["y"] >= -1 and d["x"] + d["w"] <= w + 1 and d["y"] + d["h"] <= h + 1, d
        if d.get("kind") == 2 and d["align"] == 0:
            assert d["x"] + len(d["text"]) * d["size"] * 0.56 <= w + 2, d


def test_nothing_is_drawn_again_while_a_small_move_plays():
    """The fades, slides and the draining bar are placed by the GPU: hud_paint
    runs only when what's shown changes."""
    hud = C[C.index("static int hud_overlays("):C.index("// Test mode: the menu as drawn")]
    for m in re.finditer(r"hud_paint\(", hud):
        before = hud[max(0, m.start() - 420):m.start()]
        assert re.search(r"if\(hud_dirty|if\(!t->w \|\| moved\)|if\(v != volume_drawn|if\(big != big_drawn|if\(level >= 0\)", before)
