"""From the 5 Dec streams that kept reconnecting (v1.69): frozen pictures with
video still arriving get keyframes before a reconnect, PSN retries spread out,
and the summary names the freezes, not only the last failure."""

from pathlib import Path

from psrelay.core.report import StreamReport

ROOT = Path(__file__).resolve().parents[1]


def test_engine_asks_for_keyframes_before_reconnecting_while_video_arrives():
    src = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
    assert "#define FREEZE_ARRIVING_LIMIT_MS 15000" in src
    assert "last_video_in_ms = (long long)now_ms();" in src
    i = src.index("frozen_ms <= FREEZE_ARRIVING_LIMIT_MS")
    assert "want_idr = true;" in src[i:i + 600]


def test_summary_names_the_freezes_before_the_last_failure():
    r = StreamReport("PS5")
    r.feed_line("READY")
    r.feed_line("QUIT 2 The picture froze: no new frames from the PS5 for a few seconds")
    r.feed_line("READY")
    r.feed_line("QUIT 2 The picture froze: no new frames from the PS5 for a few seconds")
    r.feed_line("READY")
    r.feed_line("QUIT 2 Your PS5 didn't answer through PSN")
    r.on_watchdog("failed", "Gave up after 2 reconnects.", 0, 2)
    e = r.ending()
    assert e.title.startswith("Your PS5 didn't answer through PSN")
    assert "Before that:" in e.detail and "(2×)" in e.detail


def test_psn_retries_spread_out():
    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import Watchdog

    t = [0.0]
    wd = Watchdog(WatchdogSettings(), launch=lambda: None, kill=lambda h: None, on_change=lambda s: None, clock=lambda: t[0])
    wd.min_retry_s = 4.0
    delays = []
    for _ in range(3):
        wd._fault("stall")
        delays.append(wd._relaunch_at - t[0])
    assert delays == [4.0, 8.0, 12.0]


def test_wifi_connection_attributes_are_read_at_the_right_offsets():
    import struct

    from psrelay.core.wifi import describe_sample, parse_connection

    raw = bytearray(600)
    raw[560:566] = bytes([0xaa, 0xbb, 0xcc, 0x01, 0x02, 0x03])
    struct.pack_into("<III", raw, 576, 72, 866000, 780000)
    s = parse_connection(bytes(raw))
    assert s == {"bssid": "aa:bb:cc:01:02:03", "signal": 72, "rx_kbps": 866000, "tx_kbps": 780000}
    s["channel"] = 36
    assert describe_sample(s) == "Wi-Fi: signal 72%, channel 36 (5 GHz), link 866/780 Mbps, AP aa:bb:cc:01:02:03"
