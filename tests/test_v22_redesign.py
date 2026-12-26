"""v2.2's glass-dashboard redesign: the per-minute timeline behind the stream
summary and the Recent streams tiles, the home screen's three tiles, the
launch and reconnect screens, and the TV menu's read-only tiles."""

import re
from pathlib import Path

from psrelay.core import report
from psrelay.core.report import StreamReport

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
CSS = (WEB / "style.css").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
KT = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki" / "stream"


def _stream(monkeypatch, minutes=5, drop_at_min=None):
    clock = [1000.0]
    monkeypatch.setattr(report.time, "time", lambda: clock[0])
    r = StreamReport("Living Room PS5", engine="psrelay", settings={"fps": 60})
    r.on_watchdog("starting", "Connecting", 0, 0)
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    for i in range(minutes * 12):
        clock[0] += 5
        if drop_at_min is not None and i == drop_at_min * 12:
            r.on_watchdog("recovering", "No video", 0, 1)
            clock[0] += 9
            r.on_watchdog("streaming", "", 20000, 1)
        mb = 10.0 if 24 <= i < 36 else 25.0
        r.feed_line(f"STATS fps=60.0 mbps={mb} ps_target=30000 loss=0.0 lost={i} rtt_ms=20.0 decode=hw res=1920x1080")
    return r


def test_timeline_is_one_point_a_minute(monkeypatch):
    tl = _stream(monkeypatch).timeline()
    assert tl["step_min"] == 1 and len(tl["mbps"]) in (5, 6)  # the last sample may open minute 6
    assert tl["mbps"][0] == 25.0 and tl["mbps"][2] < 15  # the rough minute shows
    assert tl["aim"][0] == 30.0 and tl["drops"] == []


def test_timeline_marks_a_reconnect(monkeypatch):
    tl = _stream(monkeypatch, drop_at_min=3).timeline()
    assert len(tl["drops"]) == 1 and tl["drops"][0]["len_s"] == 9
    assert 170 <= tl["drops"][0]["at_s"] <= 190


def test_summary_carries_the_timeline_and_history_keeps_200():
    assert report.KEEP_SESSIONS == 200
    assert '"timeline": self.timeline()' in (ROOT / "psrelay" / "core" / "report.py").read_text(encoding="utf-8")


def test_home_shows_the_last_stream():
    assert 'id="hero-last"' in HTML and "function lastStreamLine()" in APP and "openHistory()" in APP


def test_new_screens_have_styles():
    for cls in (".s-row", ".chart-key) .aim", ".chart-key) .drop"):
        assert cls in CSS, cls


def test_reconnect_holds_the_game():
    assert "Your game is still running on the PS5" in APP
    assert "recent_mbps" in (ROOT / "psrelay" / "core" / "runner.py").read_text(encoding="utf-8")


def test_tv_menu_has_read_only_tiles():
    act = (KT / "StreamActivity.kt").read_text(encoding="utf-8")
    stats = (KT / "StreamMenuStats.kt").read_text(encoding="utf-8")
    assert "liveHistory.push(b[0], b[1], b[3], shown[2], shown[1]" in act and "StreamMenuStats.header(" in act
    assert "FOCUS_BLOCK_DESCENDANTS" in stats  # the D-pad goes straight to the actions
    # v2.40: the Windows Control Center's four numbers, in its order and words.
    strings = (KT.parents[4] / "res" / "values" / "strings.xml").read_text(encoding="utf-8")
    cc = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")
    at = [stats.index("tile(R.string.psrelay_tile_%s," % k) for k in ("fps", "delay", "bitrate", "lost")]
    assert at == sorted(at)
    for k, w in (("fps", "Frame rate"), ("delay", "Delay"), ("bitrate", "Bitrate"), ("lost", "Frames lost")):
        assert '<string name="psrelay_tile_%s">%s</string>' % (k, w) in strings and '{L"%s", L"%%.' % w in cc
