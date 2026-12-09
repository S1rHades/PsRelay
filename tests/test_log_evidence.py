"""v1.93: logs that carry the evidence past investigations lacked: who ended a
stream and how the link looked then (rest mode vs a one-way blackout), each
interval's worst moments, settings changes with their source, what the user
did in the menus, and the network type. Android keeps parity."""

import logging
import re
from pathlib import Path
from types import SimpleNamespace

from psrelay.core import report as rp
from psrelay.core.config import AppConfig
from psrelay.core.runner import STUDY_SETTINGS, kill_tree

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
CPP = ROOT / "android" / "app" / "src" / "main" / "cpp"
KT = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki"

REST = ('END by="ps5: Server shutting down" code=0 uplink_resends=0 uplink_last_ack_ms=420 rx_last_ms=15 '
        'shown_last_ms=33 rtt_ms=85.0 run_s=5200 text="Server shutting down"')
BLACKOUT = ('END by="link: The connection to your PS5 broke: nothing PSRelay sent got through for 11 s, then the PS5 closed '
            'the stream (Server shutting down)" code=2 uplink_resends=9 uplink_last_ack_ms=11200 rx_last_ms=40 shown_last_ms=60 '
            'rtt_ms=90.0 run_s=300 text="The connection to your PS5 broke: nothing PSRelay sent got through for 11 s"')


def test_end_line_tells_rest_mode_from_a_one_way_blackout():
    rest = rp.parse_end(REST)
    assert rest["who"] == "ps5" and rest["uplink_ok"] is True
    assert rest["uplink_last_ack_ms"] == 420 and rest["rtt_ms"] == 85.0 and rest["text"] == "Server shutting down"
    cut = rp.parse_end(BLACKOUT)
    assert cut["who"] == "link" and "uplink_ok" not in cut and cut["uplink_resends"] == 9
    # A PS5 that stopped hearing us, below the link watch's 3 resends: not "ok".
    half = rp.parse_end(REST.replace("uplink_resends=0", "uplink_resends=5").replace("uplink_last_ack_ms=420", "uplink_last_ack_ms=6000"))
    assert half["uplink_ok"] is False
    assert rp.parse_end("STATS fps=30") is None


def test_summary_carries_the_end_and_says_the_link_was_fine():
    r = rp.StreamReport("PS5", engine="psrelay")
    r.feed_line("READY decode=hw")
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    r.feed_line(REST)
    r.feed_line("QUIT 0 Server shutting down")
    s = r.summary()
    assert s["end"]["who"] == "ps5" and s["ends_by"] == ["ps5"]
    assert s["ending"]["kind"] == "console" and "wasn't a network drop" in s["ending"]["detail"]


def test_stats_worst_moments_and_asked_rate_reach_the_summary():
    r = rp.StreamReport("PS5", engine="psrelay")
    base = "STATS fps=30 mbps=20 loss=0 lost=0 net_lost=0 ps_target=38800 asked_kbps=40000"
    r.feed_line(base + " decode_max_ms=18 draw_max_ms=6.5 shown_gap_max_ms=40 rx_gap_max_ms=30 uplink_quiet_max_ms=0 uplink_resends_max=0")
    r.feed_line(base + " decode_max_ms=90 draw_max_ms=4.0 shown_gap_max_ms=420 rx_gap_max_ms=900 uplink_quiet_max_ms=2600 uplink_resends_max=4")
    r.feed_line("[psrelay] uplink: nothing sent from here acknowledged by the PS5 for 2.1 s (3 resends); its frames still arrive")
    s = r.summary()
    assert s["worst"] == {"decode_max_ms": 90, "draw_max_ms": 6.5, "shown_gap_max_ms": 420, "rx_gap_max_ms": 900,
                          "uplink_quiet_max_ms": 2600, "stutter_intervals": 1}
    assert s["asked_mbps"] == 40.0 and s["uplink_stalls"] == 1


def test_every_stats_field_the_engine_prints_is_parsed():
    fmt = re.search(r'say\("STATS ([^"]+)"', ENGINE).group(1)
    keys = re.findall(r"(\w+)=%", fmt)
    line = "STATS " + " ".join(f"{k}=1" for k in keys)
    parsed = rp.parse_stats(line)
    missing = [k for k in keys if k not in parsed]
    assert not missing, f"STATS fields the summary can't read: {missing}"


def test_engine_says_who_ended_each_run():
    assert 'say("END by=' in ENGINE and "say_end(code, text);" in ENGINE
    for who in ('end_by_set("user: closed the stream window")', '"app: %s"', '"engine: picture froze"', '"link" : "ps5"'):
        assert who in ENGINE
    # The uplink watch logs a one-way stall the moment it starts and ends.
    assert "[psrelay] uplink: nothing sent from here acknowledged" in ENGINE
    assert "[psrelay] uplink: the PS5 acknowledges again" in ENGINE


class _Handle:
    def __init__(self):
        self.sent = []
        self.proc = SimpleNamespace(poll=lambda: None, stdin=SimpleNamespace(closed=False), wait=lambda timeout: 0)

    def send(self, line):
        self.sent.append(line)


def test_quit_command_carries_why():
    h = _Handle()
    h.quit_why = "Control Center: End stream"
    kill_tree(h)
    assert h.sent == ["QUIT Control Center: End stream"]
    h2 = _Handle()
    kill_tree(h2)
    assert h2.sent == ["QUIT"]


def test_settings_changes_are_logged_with_source_and_nothing_personal(tmp_path, caplog):
    path = tmp_path / "config.json"
    cfg = AppConfig()
    cfg.save(path)  # first save: nothing to compare with
    cfg = AppConfig.load(path)
    cfg.stream.fit = "stretch"
    cfg.stream.mic_device = "Headset of Some Person"
    with caplog.at_level(logging.INFO, logger="psrelay"):
        cfg.save(path, source="Settings page")
    text = caplog.text
    assert "Settings changed (Settings page)" in text
    assert "stream.fit fit -> stretch" in text
    assert "Some Person" not in text and "stream.mic_device (empty) -> (set)" in text
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="psrelay"):
        cfg.save(path)  # nothing changed: no line
    assert "Settings changed" not in caplog.text

    def the_control_center():
        cfg.stream.volume = 50
        cfg.save(path)

    with caplog.at_level(logging.INFO, logger="psrelay"):
        the_control_center()
    assert "Settings changed (the_control_center): stream.volume 100 -> 50" in caplog.text


def test_summary_has_the_picture_settings():
    for k in ("fit", "upscale", "present", "pacing", "recovery", "hdr", "bitrate_auto"):
        assert k in STUDY_SETTINGS
    assert "mic_device" not in STUDY_SETTINGS


def test_ui_actions_are_logged_without_private_arguments(caplog):
    from psrelay.ui import app

    calls = []

    class Fake:
        def connect(self, index):
            calls.append(index)

        def pair_console(self, host, pin, use_window=False):
            calls.append(pin)

    Fake.connect = app._logged(Fake.connect, "connect", app.UI_ACTIONS["connect"])
    Fake.pair_console = app._logged(Fake.pair_console, "pair_console", app.UI_ACTIONS["pair_console"])
    with caplog.at_level(logging.INFO, logger="psrelay"):
        Fake().connect(1)
        Fake().pair_console("192.168.1.20", "12345678")
    assert calls == [1, "12345678"]
    assert "UI: connect (index=1)" in caplog.text and "UI: pair_console" in caplog.text
    assert "12345678" not in caplog.text and "192.168" not in caplog.text
    assert app.Api.disconnect.__wrapped__  # the real Api's actions are wrapped


def test_android_parity():
    vd = (CPP / "video-decoder.c").read_text(encoding="utf-8")
    jni = (CPP / "chiaki-jni.c").read_text(encoding="utf-8")
    assert "PS5 target %u kbps, uplink %ld resends unacknowledged" in vd
    assert "PSRelay END by=%s" in jni
    api = (KT / "home" / "PsrApi.kt").read_text(encoding="utf-8")
    assert 'Log.i(TAG, "UI: $name' in api and "Settings changed (" in api and '"mic_device"' in api
    act = (KT / "stream" / "StreamActivity.kt").read_text(encoding="utf-8")
    assert 'Log.i("PSRelay", "Stream ended: ' in act and "EXTRA_BY" in act
    home = (KT / "home" / "HomeActivity.kt").read_text(encoding="utf-8")
    assert '"ended_by"' in home and "api.studySettings" in home
