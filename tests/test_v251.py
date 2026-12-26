"""v2.51: 15 of the 16 polish picks of 26 Dec 2026 (all but the sound's cushion)."""
import json
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from psrelay.core import report
from psrelay.core.config import AppConfig, Console
from psrelay.core.runner import StreamSession
from tests.test_libchiaki_video import _patcher, _src

ROOT = Path(__file__).resolve().parents[1]
STATS = "STATS fps=60.0 mbps=12.0 loss=0.0200 lost=9 rtt_ms=60 decode=hw res=1920x1080"


def _played(seconds, **kw):
    r = report.StreamReport("PS5", engine="psrelay", route="away", settings={"fps": 60, "bitrate_mbps": 40, "codec": "h265"}, **kw)
    r.feed_line("READY")
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    r.first_frame = time.time() - seconds
    for _ in range(8):
        r.feed_line(STATS)
    return r


def test_a_short_stream_gets_no_grade_and_no_advice():
    s = _played(95).summary()
    assert (s["grade"], s["tips"], s["fix"], s["cause"]) == ("Short", [], None, None)
    s = _played(301).summary()
    assert s["grade"] in ("Fair", "Good", "Poor") and s["fix"]["stream"] == {"bitrate_mbps": 15} and s["cause"]


def test_only_drops_while_playing_count():
    r = report.StreamReport("PS5", engine="psrelay")
    for n in (1, 2):  # two tries before any picture
        r.on_watchdog("recovering", "No video arrived from the PS5", 0, n)
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    r.on_watchdog("streaming", "Streaming", 0, 2)
    assert r.summary()["reconnects"] == 0
    for n in (3, 4, 5):  # one drop that took three tries
        r.on_watchdog("recovering", "Stream stalled", 0, n)
    r.on_watchdog("streaming", "Streaming", 0, 5)
    assert r.summary()["reconnects"] == 1


def test_older_streams_are_judged_the_same_way():
    old = {"played": True, "played_s": 1800, "reconnects": 3, "grade": "Fair", "fps_avg": 60, "fps_target": 60, "timeline": {"drops": []}}
    assert report.as_now(old)["reconnects"] == 0 and report.as_now(old)["grade"] == "Excellent"
    assert report.as_now({**old, "played_s": 95})["grade"] == "Short"
    kept = {**old, "timeline": None}  # nothing to check it against
    assert report.as_now(kept) == kept


def test_connect_times_are_kept_apart_by_route():
    s = [{"console": "A", "route": r, "connect_s": t} for r, t in (("home", 5), ("away", 14), ("home", 6), ("away", 60), ("away", 15), ("home", 7))]
    assert report.connect_times(s) == {"A": {"home": 6, "away": 15}}


def _session(events):
    s = StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), events.append)
    s.watchdog = SimpleNamespace(handle=SimpleNamespace(sent=[]), _clock=time.monotonic, _started_at=0, status=SimpleNamespace(state=None))
    s.watchdog.handle.send = s.watchdog.handle.sent.append
    return s


def test_the_reason_is_the_engines_own_in_plain_words():
    s = _session([])
    s.report.feed_line("QUIT 2 Your PS5 took too long to send its details for the video")
    crash = "The streaming engine stopped unexpectedly (code 2). Reconnecting in 4s"
    assert s._plain_reason(crash) == "Your PS5 took too long to send its details"
    assert s._plain_reason("Stream stalled (no data for 4s). Reconnecting in 1s") == "Stream stalled (no data for 4s)"
    s.report.feed_line("READY")  # the next run said nothing: not the last one's reason
    assert s._plain_reason(crash) == "The streaming engine stopped unexpectedly (code 2)"


def test_the_reason_stays_while_the_next_try_runs(monkeypatch):
    from psrelay.core.watchdog import State, Status

    events = []
    s = _session(events)
    monkeypatch.setattr(s, "_note_network", lambda: None)
    s._on_watchdog(Status(state=State.STARTING, reason="Reconnecting", recoveries=1))
    assert events[-1]["reason"] == ""  # the page keeps the one it has
    s._on_watchdog(Status(state=State.STARTING, reason="Connecting"))
    assert events[-1]["reason"] == "Connecting"


def test_the_login_pin_is_asked_once_and_never_logged(caplog):
    events = []
    s = _session(events)
    h = s.watchdog.handle
    s._engine_line("LOGIN_PIN 0")
    assert events == [{"type": "login_pin", "wrong": False}] and h.waiting_pin
    with caplog.at_level("DEBUG"):
        s.enter_login_pin("4821")
        s._engine_line("LOGIN_PIN 0")  # a reconnect: answered from memory
    assert h.sent == ["PIN 4821", "PIN 4821"] and len(events) == 1 and not h.waiting_pin
    s._engine_line("LOGIN_PIN 1")  # wrong: asked again, and forgotten
    assert events[-1] == {"type": "login_pin", "wrong": True} and s._login_pin == ""
    assert "4821" not in caplog.text and "4821" not in json.dumps(s.report.summary())
    app = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    assert '"login_pin": ()' in app  # the menu's log names the action, not the PIN


def test_waiting_for_the_pin_is_not_a_failed_connect():
    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import State, Watchdog

    now = [0.0]
    h = SimpleNamespace(pid=1, poll=lambda: None, inbound_bytes=lambda: 0, is_hung=lambda: False, kill=lambda: None,
                        video_started=False, exact_video_signal=True, waiting_pin=True)
    wd = Watchdog(WatchdogSettings(handshake_timeout_s=30), launch=lambda: h, kill=lambda x: None, clock=lambda: now[0])
    wd.start()
    for now[0] in range(0, 300, 5):
        wd.tick()
    assert wd.status.state == State.STARTING
    h.waiting_pin = False
    for now[0] in range(300, 330, 5):  # then a full wait for the picture
        wd.tick()
    assert wd.status.state == State.RECOVERING


def test_the_menu_opens_after_450_ms_also_with_an_older_config():
    assert AppConfig().ps_long_press_ms == 450
    assert AppConfig._from_raw({"config_version": 5, "ps_long_press_ms": 600}).ps_long_press_ms == 450
    assert AppConfig._from_raw({"config_version": 5, "ps_long_press_ms": 900}).ps_long_press_ms == 900


GATE = r"""
#include <stdio.h>
#include "start_gate.h"
/* Frames every 16.7 ms, with a gap of `gap` ms after `at` ms: when is it shown? */
static double shown(double at, double gap, double every)
{
	StartGate g = {0};
	for(double t = 1000, off = 0; t < 9000; t += every)
	{
		if(!off && t - 1000 >= at) off = gap;
		if(start_gate(&g, t + off, t + off, 16.7)) return t + off - 1000;
	}
	return -1;
}
int main(void)
{
	StartGate g = {0};
	start_gate(&g, 5000, 5000, 16.7);
	/* The menu drawn for 500 ms on the first picture: the next one isn't late. */
	StartGate b = {0};
	start_gate(&b, 1000, 1000, 16.7);
	start_busy(&b, 500);
	double t = 1510;
	while(!start_gate(&b, t, t, 16.7)) t += 16.7;
	printf("%.0f %.0f %.0f %d %d %.0f\n", shown(1e9, 0, 16.7), shown(200, 150, 16.7), shown(1e9, 0, 80), start_late(&g, 5999), start_late(&g, 6000), t - 1000);
	return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_the_stream_is_shown_once_pictures_come_steadily(tmp_path):
    (tmp_path / "g.c").write_text(GATE)
    subprocess.run(["gcc", "-Wall", "-Werror", "-I", str(ROOT / "engine"), "-o", str(tmp_path / "g"), str(tmp_path / "g.c")], check=True)
    steady, after_gap, never_steady, early, late, busy = map(float, subprocess.run([str(tmp_path / "g")], capture_output=True, text=True).stdout.split())
    assert 300 <= steady < 320  # a clean start waits 0.3 s
    assert 640 < after_gap < 700  # 0.3 s after the gap ended
    assert 1000 <= never_steady < 1090  # never more than about a second
    assert (early, late) == (0, 1)
    assert busy < 520  # not 0.3 s after the drawing


def test_the_engine_gets_the_menu_ready_while_hidden():
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    loop = src[src.index("StartGate start ="):]
    assert loop.index("start_gate(&start") < loop.index("start_busy(&start, now_ms() - t0)") < loop.index("SendMessageW(hwnd, WM_APP + 1")
    assert "SecureZeroMemory(pin" in src


def test_the_ps5_gets_longer_while_it_still_talks(tmp_path):
    src = _src()
    if src is None:
        pytest.skip("no chiaki-ng source")
    shutil.copytree(src / "lib", tmp_path / "lib")
    m = _patcher()
    for name in ("patch_session", "patch_psn_connect", "patch_psn_punch", "patch_psn_answer", "patch_offer_wait"):
        getattr(m, name)(tmp_path)
    files = ["src/remote/holepunch.c", "src/ctrl.c", "src/session.c", "include/chiaki/remote/holepunch.h"]
    text = {f: (tmp_path / "lib" / f).read_text(encoding="utf-8") for f in files}
    m.patch_offer_wait(tmp_path)
    assert text == {f: (tmp_path / "lib" / f).read_text(encoding="utf-8") for f in files}  # a second run changes nothing
    hp = text["src/remote/holepunch.c"]
    a = hp.index("PSRELAY_PUNCH_TIMEOUT_SEC * 1000", hp.index("PSRELAY_OFFER_MORE_SEC 15"))
    block = hp[a:hp.index("Timed out waiting for OFFER", a)]
    assert block.index("PSRELAY_PUNCH_TIMEOUT_SEC * 1000") < block.index("< PSRELAY_STILL_TALKING_MS") < block.index("PSRELAY_OFFER_MORE_SEC * 1000")
    assert "psrelay_ctrl_heard = (uint32_t)chiaki_time_now_monotonic_ms()" in text["src/ctrl.c"] and "took too long to send its details" in text["src/session.c"]
    if shutil.which("gcc"):
        inc = [f"-I{tmp_path}/lib/include", f"-I{tmp_path}/lib/src", "-I/usr/include/json-c"]
        for f in ("src/ctrl.c", "src/session.c"):
            r = subprocess.run(["gcc", "-fsyntax-only", "-w", *inc, str(tmp_path / "lib" / f)], capture_output=True, text=True)
            if "No such file" in r.stderr:
                pytest.skip("libchiaki's own dependencies aren't here")
            assert r.returncode == 0, r.stderr[-2000:]
