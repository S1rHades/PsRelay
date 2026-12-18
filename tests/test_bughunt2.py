"""v1.56 fixes from the second bug hunt (Python side, plus source checks of
the engine fixes, which build only on Windows)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_end_stream_during_a_reconnect_is_not_undone():
    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import Watchdog
    spawned = []
    wd = Watchdog(WatchdogSettings(), launch=lambda: spawned.append(1) or object(), kill=lambda h: None)
    wd.stop_by_user()
    assert wd.start_unless_stopped() is False and spawned == []
    wd2 = Watchdog(WatchdogSettings(), launch=lambda: spawned.append(1) or object(), kill=lambda h: None)
    assert wd2.start_unless_stopped() is True and spawned == [1]


def test_end_stream_does_not_wait_for_a_slow_launch():
    """App audit 18 Dec, 3: a reconnect through PSN renews the token while
    launching; End Stream must not wait for that, and the late engine is stopped."""
    import threading
    import time

    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import State, Watchdog
    go, killed = threading.Event(), []
    h = object()
    wd = Watchdog(WatchdogSettings(), launch=lambda: go.wait(5) and h, kill=killed.append)
    t = threading.Thread(target=wd.start_unless_stopped)
    t.start()
    time.sleep(0.1)  # the launch is now waiting (like a slow Sony)
    t0 = time.monotonic()
    wd.stop_by_user("End Stream")
    assert time.monotonic() - t0 < 1.0 and wd.status.state == State.STOPPED
    go.set()
    t.join(5)
    assert killed == [h] and wd.handle is None


def test_frame_rate_grade_ignores_the_seconds_before_the_picture():
    from psrelay.core.report import StreamReport
    r = StreamReport("PS5", engine="psrelay", settings={"fps": 60, "bitrate_mbps": 30, "resolution": 1080, "codec": "h265"})
    r.on_watchdog("starting", "Connecting", 0, 0)
    for _ in range(10):  # a PSN connect: STATS on a timer, no picture yet
        r.feed_line("STATS fps=0.0 mbps=0.0 loss=0.0000 lost=0 rtt_ms=0 decode=hw res=0x0 draw_ms=0.0 pacing_ms=0.0")
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    for _ in range(60):
        r.feed_line("STATS fps=59.9 mbps=28.0 loss=0.0010 lost=0 rtt_ms=30 decode=hw res=1920x1080 draw_ms=6.0 pacing_ms=1.0")
    r.user_stopped = True
    r.on_watchdog("stopped", "Stream ended", 0, 0)
    s = r.summary()
    assert s["fps_avg"] == 59.9 and s["fps_min"] == 59.9   # was 51.4 and 0
    assert s["draw_ms"] == 6.0 and s["pacing_ms"] == 1.0
    assert s["grade"] == "Excellent"


def test_a_removed_experiment_key_ends_the_experiment(tmp_path):
    from psrelay.core.config import AppConfig
    p = tmp_path / "config.json"
    cfg = AppConfig()
    cfg.stream.exp_launch_rtt_ms = 2
    cfg.save(p)
    d = json.loads(p.read_text(encoding="utf-8"))
    del d["stream"]["exp_launch_rtt_ms"]  # the A/B test is over
    p.write_text(json.dumps(d), encoding="utf-8")
    cfg.save(p)                           # e.g. a volume change in the open app
    assert cfg.stream.exp_launch_rtt_ms == 0
    assert json.loads(p.read_text(encoding="utf-8"))["stream"]["exp_launch_rtt_ms"] == 0


def test_control_center_changes_are_saved_at_the_end_of_the_stream_not_during_it():
    src = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    cc = src[src.index('if kind != "CCSET"'):src.index("def set_fullscreen(self, on: bool)")]
    # streaming: marked, then return before any save or UI push
    assert cc.index("self._cfg_dirty = True") < cc.index("self.cfg.save()")
    assert "self._save_cc_changes()" in src
    run = (ROOT / "psrelay" / "core" / "runner.py").read_text(encoding="utf-8")
    ff = run[run.index('if line.startswith("FIRST_FRAME")'):run.index("PSRelay's engine says what it's doing")]
    assert "self.cfg.save()" not in ff and "_save_quietly" in ff  # not on the log-pump thread


ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")


def test_engine_judges_a_frame_taken_while_pacing():
    pacing = ENGINE[ENGINE.index("ChiakiFfmpegFrame newer = take_latest();"):]
    pacing = pacing[:pacing.index("if(frames_rendered == 0)")]
    assert "hold_decide(&fhold, taken_damaged" in pacing and "frames_hidden++" in pacing


def test_engine_writes_each_output_line_in_one_locked_call():
    say = re.search(r"static void say\(const char \*fmt, \.\.\.\)\n\{.*?\n\}", ENGINE, re.S).group(0)
    assert "AcquireSRWLockExclusive" in say and "fwrite(buf" in say and "vfprintf(stdout" not in say


def test_engine_exit_code_follows_the_first_quit_reason():
    q = re.search(r"static void engine_quit\(int code, const char \*text\)\n\{.*?\n\}", ENGINE, re.S).group(0)
    assert "if(!exit_code)" not in q
    assert q.index("atomic_exchange(&said, true)") < q.index("exit_code = code")


def test_engine_sends_the_pad_when_the_control_center_opens_or_closes():
    assert "bool nav_flip = nav_mode != nav_sent;" in ENGINE and "if(nav_flip)\n\t\t\tchanged = true;" in ENGINE


def test_pacing_follows_the_frames_schedule_not_the_last_present():
    loop = ENGINE[ENGINE.index("// Adaptive pacing: show frames on a steady rhythm."):ENGINE.index("bool shown = present_ex(") + 320]
    assert "double target = last_due + frame_ms;" in loop and "last_present + frame_ms" not in loop
    assert "last_due = due;" in loop


def test_jitter_is_measured_on_network_arrival():
    j = ENGINE[ENGINE.index("// How evenly frames arrive"):ENGINE.index("// Smart frame recovery (v1.41")]
    assert "taken_arrived_ms" in j and "last_arrival = net_arrival;" in j


def test_control_center_blur_never_steps_the_upscaler_down():
    s = ENGINE[ENGINE.index("bool shown = present_ex("):ENGINE.index("cfg.fps, &slow_draws);")]
    assert "if(nav_mode)\n\t\t\tslow_draws = 0;" in s and "!nav_mode && last_gpu_ms >= 0" in s


def test_engine_opts_out_of_power_throttling_at_start():
    main = ENGINE[ENGINE.index("int main(int argc, char **argv)\n{"):]
    assert main.index("no_power_throttling();") < main.index("chiaki_lib_init()")


def test_control_center_fonts_are_made_once_not_per_draw():
    import re
    ENGINE2 = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    g = re.search(r"static void cc_glyphs\(const CcDraw \*d, HDC dc\)\n\{.*?\n\}", ENGINE2, re.S).group(0)
    assert "CreateFontW" not in g and "DeleteObject(font)" not in g and "cc_font(" in g


def test_libchiaki_network_and_audio_threads_get_the_priority_boost():
    E = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert E.index("static void boost_once(") < E.index("static void audio_frame_cb(")
    a = E[E.index("static void audio_frame_cb("):][:400]
    v = E[E.index("static bool video_sample_cb("):][:600]
    assert 'boost_once("audio")' in a and 'boost_once("network")' in v


def test_a_frame_taken_while_pacing_brings_its_own_arrival_time():
    """v2.17 (ponytail audit 1): after a newer frame replaces the one being
    paced, jitter and frame generation use the newer frame's arrival time."""
    s = ENGINE[ENGINE.index("fr = newer;"):ENGINE.index("fr = newer;") + 600]
    assert "net_arrival = taken_arrived_ms;" in s and "last_arrival = net_arrival;" in s


def test_render_thread_never_asks_windows_for_the_refresh_rate():
    """v2.17 (ponytail audit 5): the window thread reads it; the render
    thread only reads the stored value."""
    rt = ENGINE[ENGINE.index("static DWORD WINAPI render_thread("):]
    rt = rt[:rt.index("\n}\n")]
    assert "display_refresh_hz(" not in rt and "EnumDisplaySettingsW" not in rt
    assert rt.count("disp_refresh_hz") == 2
    assert "disp_refresh_hz = (int)display_refresh_hz(hwnd);" in ENGINE
