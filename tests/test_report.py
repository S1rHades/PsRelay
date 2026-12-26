"""Stream summaries, plain-language endings and the shareable diagnostics report."""

from psrelay.core import diagnostics, report
from psrelay.core.report import StreamReport


def stream(lines, **kw):
    r = StreamReport("Living Room PS5", engine="psrelay", settings={"fps": 60, "bitrate_mbps": 30, "resolution": 1080, "codec": "h265"})
    r.on_watchdog("starting", "Connecting", 0, 0)
    for line in lines:
        r.feed_line(line)
    for k, v in kw.items():
        setattr(r, k, v)
    return r


GOOD = ["FIRST_FRAME 1920x1080 decode=hw", "AUDIO 48000 Hz 2 ch", "PAD DualSense Wireless Controller",
        "STATS fps=59.9 mbps=28.0 loss=0.0010 lost=0 rtt_ms=3.1 decode=hw res=1920x1080",
        "STATS fps=59.7 mbps=29.0 loss=0.0020 lost=2 rtt_ms=3.3 decode=hw res=1920x1080"]


def test_user_ending_and_numbers():
    r = stream(GOOD, user_stopped=True)
    r.on_watchdog("stopped", "Stream ended", 0, 0)
    s = r.summary()
    assert s["ending"]["kind"] == "user" and s["played"]
    assert s["fps_avg"] == 59.8 and s["fps_min"] == 59.7 and s["mbps_avg"] == 28.5
    assert s["loss_max_pct"] == 0.2 and s["frames_lost"] == 2 and s["decode"] == "hw" and s["rtt_ms"] == 3.2
    assert s["grade"] == "Excellent" and s["controllers"] == ["DualSense Wireless Controller"]


def test_console_closed_the_stream():
    r = stream(GOOD + ["QUIT 2 Remote has disconnected from Stream Connection the because Server shut down"])
    r.on_watchdog("failed", "The streaming engine stopped unexpectedly (code 2). Gave up after 3 reconnects.", 0, 3)
    e = r.summary()["ending"]
    assert e["kind"] == "console" and "ended the stream" in e["title"] and "3 times" in e["detail"]


def test_network_drop_gives_a_reason_and_a_tip():
    r = stream(GOOD)
    r.on_watchdog("recovering", "Stream stalled (no data for 4s). Reconnecting in 1s", 0, 1)
    r.on_watchdog("failed", "Stream stalled (no data for 4s). Gave up after 3 reconnects.", 0, 3)
    s = r.summary()
    assert s["ending"]["kind"] == "network" and "5 GHz" in s["ending"]["tip"]
    assert s["reconnects"] == 1  # one drop, however many tries (v2.51)
    assert any("reconnected" in t for t in report.grade({**s, "played_s": 600})[1])


def test_crash_without_a_reason():
    r = stream(GOOD)
    r.on_watchdog("failed", "The streaming engine stopped unexpectedly (code -1073741819). Gave up after 3 reconnects.", 0, 3)
    assert r.summary()["ending"]["kind"] == "crash"


def test_known_libchiaki_reasons():
    assert report.explain("Remote Play on Console is already in use").kind == "error"
    assert "PSN" in report.explain("Your PS5 didn't answer through PSN. It's off").title
    assert report.explain("something new").kind == "error"


def test_poor_stream_grade_and_tips():
    r = stream(["FIRST_FRAME", "STATS fps=40.0 mbps=12.0 loss=0.0600 lost=90 rtt_ms=60 decode=sw res=1280x720"], user_stopped=True)
    s = r.summary()
    assert s["grade"] in ("Fair", "Poor") and len(s["tips"]) >= 3


def test_history_keeps_the_last_sessions(tmp_path):
    p = tmp_path / "s.jsonl"
    for i in range(report.KEEP_SESSIONS + 5):
        report.save({"n": i}, p)
    got = report.recent(3, p)
    assert [x["n"] for x in got] == [report.KEEP_SESSIONS + 2, report.KEEP_SESSIONS + 3, report.KEEP_SESSIONS + 4]


def test_report_never_contains_secrets():
    text = ("regist_key=1a2b3c4d00000000 morning: 000102030405060708090a0b0c0d0e0f\n"
            "psn_token=eyJhbGciOiJIUzI1NiJ9.abcdefghijklmnopqrstuvwxyz0123456789ABCDEF\n"
            "duid 0000000700410080abababababababababababababababab\n"
            "user me@example.com account KgAAAAAAAAA= online Player_One\n"
            "ordinary line: 1080p 60 fps, 192.168.1.20")
    out = diagnostics.redact(text, ["KgAAAAAAAAA=", "Player_One"])
    for secret in ("1a2b3c4d", "000102030405", "eyJhbGci", "abababab", "me@example.com", "KgAAAAAAAAA=", "Player_One"):
        assert secret not in out, secret
    assert "ordinary line: 1080p 60 fps, 192.168.1.20" in out


def test_full_report_builds_and_is_redacted(monkeypatch, tmp_path):
    import time as _t

    from psrelay.core import config, psn
    from psrelay.core.config import AppConfig, Console

    monkeypatch.setattr(config, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(diagnostics, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(report, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(diagnostics, "connection_test", lambda extra=None: ["auth.api.sonyentertainmentnetwork.com IPv4: ok"])
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "engine-20261128.log").write_text("READY decode=hw\nSTATUS Asking PSN for your PS5\nQUIT 2 Stream stalled\n")
    (logs / "psrelay-20261128.log").write_text("INFO Starting PSRelay's engine for Living Room PS5\n")
    report.save({"console": "Living Room PS5", "ending": {"title": "You ended the stream"}})
    cfg = AppConfig()
    cfg.consoles = [Console("Living Room PS5", "192.168.1.20", "PS5-1")]
    acc = psn.Account("Player_One", "KgAAAAAAAAA=", "4242424242", "RT", auth_token="tok", expires_at=_t.time(), duid="0000000700410080" + "cd" * 16)
    text = diagnostics.build(cfg, acc, None)
    assert "PSRelay diagnostics report" in text and "QUIT 2 Stream stalled" in text and "You ended the stream" in text
    assert "PSN connections ready" in text
    for secret in ("KgAAAAAAAAA=", "Player_One", "4242424242", "cdcdcdcd"):
        assert secret not in text


def test_connection_test_reports_failures_instead_of_raising(monkeypatch):
    import socket

    def boom(*a, **k):
        raise TimeoutError("timed out")
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket, "getaddrinfo", lambda h, p, fam, t: [(fam, t, 0, "", ("203.0.113.5", 443) if fam == socket.AF_INET else ("2001:db8::1", 443, 0, 0))])
    lines = diagnostics.connection_test()
    assert any(l.startswith("auth.api.sonyentertainmentnetwork.com IPv4: FAILED") for l in lines)
    assert all("FAILED" in l for l in lines)


def test_psn_requests_retry_then_explain(monkeypatch):
    import urllib.error
    import urllib.request

    from psrelay.core import psn

    calls = []

    def fail(req, timeout=0):
        calls.append(1)
        raise urllib.error.URLError(TimeoutError("timed out"))
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    monkeypatch.setattr(psn.time, "sleep", lambda s: None)
    try:
        psn._json(urllib.request.Request("https://auth.api.sonyentertainmentnetwork.com/x"))
        assert False
    except psn.PSNError as e:
        assert len(calls) == 3 and "after 3 tries" in str(e) and "timed out" in str(e)


def test_psn_regist_failure_is_explained():
    from psrelay.core import report

    e = report.explain("The Console Registration using PSN has failed")
    assert "PSN handshake" in e.title


def test_one_lossy_snapshot_doesnt_make_a_poor_stream():
    import time as _t
    from psrelay.core import report

    r = report.StreamReport("PS5", settings={"fps": 30})
    r.first_frame = _t.time() - 600
    for i in range(100):
        loss = "0.2006" if i == 3 else "0.0000"
        r.feed_line(f"STATS fps=30.0 mbps=20.0 loss={loss} lost=0 net_lost=0 local_drop=0 rtt_ms=20.0 decode=hw res=1920x1080 jitter_ms=1.0 pacing_ms=2.0 fec_fail=0 hidden=0 draw_ms=3.0 upscale=1 skipped=0")
    s = r.summary()
    assert s["loss_avg_pct"] < 1 and s["loss_max_pct"] > 20
    assert s["grade"] in ("Excellent", "Good")


def test_pads_listed_once_and_user_close_is_user():
    from psrelay.core import report

    r = report.StreamReport("PS5")
    for _ in range(4):
        r.feed_line("PAD DualSense Wireless Controller")
    r.feed_line("QUIT 0 You closed the stream")
    s = r.summary()
    assert s["controllers"] == ["DualSense Wireless Controller"] and s["controller_reconnects"] == 3
    assert s["ending"]["kind"] == "user"


def test_local_drops_get_their_own_tip():
    import time as _t
    from psrelay.core import report

    r = report.StreamReport("PS5", settings={"fps": 60})
    r.first_frame = _t.time() - 300
    r.feed_line("STATS fps=59.0 mbps=20.0 loss=0.0000 lost=120 net_lost=5 local_drop=115 rtt_ms=20.0 decode=hw res=1920x1080 jitter_ms=1.0 pacing_ms=2.0 fec_fail=0 hidden=0 draw_ms=14.0 upscale=2 skipped=0")
    assert any("dropped on this PC" in t for t in r.summary()["tips"])


def test_totals_add_up_across_engine_runs():
    from psrelay.core import report

    r = report.StreamReport("PS5")
    for run in ((513, 17), (9, 1)):
        r.feed_line("READY")
        r.feed_line("PAD DualSense Wireless Controller")
        r.feed_line(f"STATS fps=60.0 mbps=10.0 loss=0.0 lost={run[0]} net_lost={run[0]} local_drop=0 rtt_ms=100.0 decode=hw res=1920x1080 jitter_ms=1.0 pacing_ms=0.0 fec_fail={run[1]} hidden=0")
    s = r.summary()
    assert s["net_lost"] == 522 and s["fec_failures"] == 18
    assert s["controller_reconnects"] == 0  # one PAD per run is not a reconnect


def test_ps5_shutting_down_is_the_console_not_an_error():
    from psrelay.core import report

    r = report.StreamReport("PS5")
    r.feed_line("QUIT 0 Server shutting down")
    assert r.ending().kind == "console" and "PS5" in r.ending().title


def test_ps5_closing_after_our_side_went_dead_is_a_network_drop():
    from psrelay.core import report

    r = report.StreamReport("PS5")
    r.feed_line("QUIT 2 The connection to your PS5 broke: nothing PSRelay sent got through for 14 s, "
                "then the PS5 closed the stream (Server shutting down)")
    assert r.ending().kind == "network" and "dropped" in r.ending().title


def test_latency_ignores_samples_before_the_first_picture():
    from psrelay.core.report import StreamReport
    r = StreamReport("PS5")
    r.feed_line("STATS fps=0.0 mbps=0.1 loss=0 lost=0 rtt_ms=90 decode=hw res=1920x1080 decode_ms=0.0 pc_ms=432.1")
    for _ in range(4):
        r.feed_line("STATS fps=57.0 mbps=8.5 loss=0 lost=0 rtt_ms=94 decode=hw res=1920x1080 decode_ms=0.2 pc_ms=19.0")
    s = r.summary()
    assert s["pc_ms"] == 19.0


def test_audio_and_unshown_counters_are_read_and_add_up_across_reconnects():
    from psrelay.core.report import StreamReport, parse_stats
    st = parse_stats("STATS fps=58 unshown=3 audio_underrun=2 audio_drop=1 audio_q_ms=41")
    assert st["unshown"] == 3 and st["audio_underrun"] == 2 and st["audio_drop"] == 1 and st["audio_q_ms"] == 41.0
    r = StreamReport("PS5")
    r.feed_line("READY")
    r.feed_line("STATS fps=58 audio_underrun=4 audio_drop=1")
    r.feed_line("READY")  # reconnect: the engine's counters start again
    r.feed_line("STATS fps=58 audio_underrun=2 audio_drop=0")
    s = r.summary()
    assert s["audio_underruns"] == 6 and s["audio_dropped"] == 1


def test_tip_suggests_a_bitrate_near_what_the_ps5_actually_sends_when_lossy():
    from psrelay.core.report import grade
    s = {"played": True, "fps_avg": 58, "fps_target": 60, "loss_avg_pct": 1.2, "mbps_p90": 13.4,
         "settings": {"bitrate_mbps": 25, "codec": "h265"}}
    _, tips = grade(s)
    assert any("about 15 Mbps" in t for t in tips)
    s["loss_avg_pct"] = 0.0  # no loss: nothing to gain, no tip
    _, tips = grade(s)
    assert not any("Mbps (bitrate set" in t for t in tips)


def test_no_picture_from_psrelays_engine_is_not_a_played_stream():
    from psrelay.core.report import StreamReport
    r = StreamReport("PS5", engine="psrelay")
    r.on_watchdog("streaming", "Streaming", 0, 0)
    assert not r.played
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    assert r.played


def test_summary_offers_one_fix_matching_its_tips():
    from psrelay.core.report import suggested_fix
    s = {"played": True, "mbps_p90": 13.4, "loss_avg_pct": 1.2, "settings": {"bitrate_mbps": 30, "codec": "h265"}}
    assert suggested_fix(s) == {"label": "Set bitrate to 15 Mbps", "stream": {"bitrate_mbps": 15}}
    assert suggested_fix({**s, "loss_avg_pct": 0}) is None
    assert suggested_fix({"played": True, "settings": {"codec": "h264"}})["stream"] == {"codec": "h265"}
    assert suggested_fix({"played": False, "settings": {"codec": "h264"}}) is None


def _stats(mbps, lost):
    return {"mbps": mbps, "net_lost": lost}


def test_ceiling_watch_spots_a_ps5_that_stays_capped_after_a_loss_burst():
    from psrelay.core.report import RateCeilingWatch
    w = RateCeilingWatch()
    feed = lambda seq: [w.feed(s) for s in seq]
    # 2 Dec: peaks of 25-31 Mbps, a collapse, then a flat ~11 Mbps ceiling in motion, no loss
    assert not any(feed([_stats(m, 0) for m in (8, 25, 31, 12, 2)]))
    assert not any(feed([_stats(2, 300), _stats(1, 900), _stats(2, 1500)]))   # the burst
    told = feed([_stats(m, 1500) for m in [2, 11, 10.5, 2, 11.3] * 6])     # 2.5 min quiet
    assert told.count(True) == 1                                             # once
    assert not any(feed([_stats(11, 1500)] * 30))


def test_ceiling_watch_stays_quiet_when_the_ps5_recovers_or_the_scene_is_static():
    from psrelay.core.report import RateCeilingWatch
    for after in ([2, 28, 30, 25] * 8, [1.5, 2.0, 1.2] * 10):
        w = RateCeilingWatch()
        for s in [_stats(m, 0) for m in (25, 31)] + [_stats(2, 400)] + [_stats(m, 400) for m in after]:
            assert not w.feed(s)


def test_ceiling_watch_uses_the_ps5_target_when_reported():
    from psrelay.core.report import RateCeilingWatch
    w = RateCeilingWatch()
    st = lambda mbps, lost, tgt: {"mbps": mbps, "net_lost": lost, "ps_target": tgt}
    # the measured rate dips in a menu, but the PS5's target stays high: not stuck
    for s in [st(30, 0, 38000), st(2, 400, 30000)] + [st(1.5, 400, 37000)] * 30:
        assert not w.feed(s)
    # target held far below where it was, no loss for 2+ minutes: stuck (even in a quiet scene)
    w = RateCeilingWatch()
    seq = [st(30, 0, 38000), st(2, 400, 20000)] + [st(2.0, 400, 11000)] * 30
    assert [w.feed(s) for s in seq].count(True) == 1


def test_stats_and_summary_carry_the_ps5_target():
    from psrelay.core.report import StreamReport, parse_stats
    line = "STATS fps=59.8 mbps=28.1 loss=0.0000 lost=0 net_lost=0 rtt_ms=40 decode=hw res=1920x1080 out_h=0 ps_target=38000"
    assert parse_stats(line)["ps_target"] == 38000
    r = StreamReport("PS5")
    for t in (38000, 38000, 11000, 11000, 11000):
        r.feed_line(line.replace("ps_target=38000", f"ps_target={t}"))
    d = r.summary()
    assert d["ps_target_mbps"] == 11.0 and d["ps_target_min_mbps"] == 11.0


def test_stats_and_summary_carry_the_audio_cushion():
    from psrelay.core.report import StreamReport, parse_stats
    line = "STATS fps=59.8 mbps=20 loss=0 rtt_ms=40 audio_underrun=0 audio_target_ms=40"
    assert parse_stats(line)["audio_target_ms"] == 40
    r = StreamReport("PS5")
    for t in (40, 60, 80, 60, 50):
        r.feed_line(line.replace("audio_target_ms=40", f"audio_target_ms={t}"))
    d = r.summary()
    assert d["audio_target_ms"] == 50 and d["audio_target_max_ms"] == 80


def test_concealed_sound_frames_are_read_and_add_up_across_reconnects():
    from psrelay.core.report import StreamReport, parse_stats
    line = "STATS fps=30 mbps=20 loss=0 rtt_ms=40 audio_underrun=0 audio_concealed=3 audio_late=1"
    assert parse_stats(line)["audio_concealed"] == 3 and parse_stats(line)["audio_late"] == 1
    r = StreamReport("PS5")
    r.feed_line(line)
    r.feed_line("READY")  # a reconnect: the new engine counts from zero
    r.feed_line(line.replace("audio_concealed=3", "audio_concealed=2"))
    d = r.summary()
    assert d["audio_concealed"] == 5 and d["audio_late"] == 2


def test_history_save_swaps_in_a_whole_file(tmp_path, monkeypatch):
    """v2.16 (ponytail audit 5): a crash mid-write must not empty the history:
    the new file is written beside it and swapped in."""
    from pathlib import Path

    from psrelay.core import report

    path = tmp_path / "sessions.jsonl"
    report.save({"n": 1}, path)
    real = Path.write_text

    def crash(self, *a, **k):
        if self.name.endswith(".tmp"):
            real(self, "{\"n\": 1}\n{\"n\"", encoding="utf-8")  # half written
            raise OSError("power cut")
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "write_text", crash)
    try:
        report.save({"n": 2}, path)
    except OSError:
        pass
    assert [s["n"] for s in report.recent(5, path)] == [1]
    monkeypatch.undo()
    report.save({"n": 3}, path)
    assert [s["n"] for s in report.recent(5, path)] == [1, 3]
    assert not (tmp_path / "sessions.jsonl.tmp").exists()


def test_every_reason_rule_can_match():
    """v2.16 (ponytail audit 8): no rule hides behind an earlier one (first match
    wins), so editing a later copy can't silently do nothing."""
    from psrelay.core import report

    seen = []
    for pattern, *_ in report.REASONS:
        for alt in pattern.split("|"):
            assert alt not in seen, f"{alt!r} is already matched by an earlier rule"
            seen.append(alt)


def test_suggested_bitrate_is_a_menu_choice():
    """v2.25 review: asked 100, carried about 54: the button offers 50 (a
    Bitrate choice) and the tip says the same, so it saves what it says."""
    from psrelay.core.report import grade, suggested_fix

    s = {"played": True, "mbps_p90": 54.0, "loss_avg_pct": 1.2, "settings": {"bitrate_mbps": 100, "codec": "h265"}}
    assert suggested_fix(s) == {"label": "Set bitrate to 50 Mbps", "stream": {"bitrate_mbps": 50}}
    assert any("about 50 Mbps" in tip for tip in grade(s)[1])
    s["mbps_p90"] = 47.9  # nearest choice 50, not 45 (second review)
    assert suggested_fix(s)["stream"] == {"bitrate_mbps": 50}
