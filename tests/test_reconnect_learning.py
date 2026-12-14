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
    # v1.71: the decision is picture_watch (the loss replay runs it); frames
    # the PS5 still sends count as arriving even when none can be decoded.
    w = src[src.index("// PICTURE_WATCH_BEGIN"):src.index("// PICTURE_WATCH_END")]
    assert "frozen > freeze_ms && !(seen && frozen <= arriving_limit_ms)" in w
    i = src.index("picture_watch(&pwatch, now_ms(),")
    assert "FREEZE_LIMIT_MS, FREEZE_ARRIVING_LIMIT_MS" in src[i:i + 200]
    assert "psrelay_frames_seen" in src[i - 1500:i]
    j = src.index("if(pw == PW_ASK)")
    assert "want_idr = true;" in src[j:j + 1200]
    # Only frames that keep coming at a healthy rate (10+ a second) earn the
    # grace: a stream that fades away still reconnects after 6 s.
    assert "if(last_second >= 10)\n\t\t\t\tseen_at = now_ms();" in src


def test_a_failed_psn_registration_is_tried_again_on_the_same_connection():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pl", ROOT / "scripts" / "patch_libchiaki.py")
    pl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pl)
    assert pl.REGIST_NEW.startswith(pl.REGIST_OLD.split("\n")[0])
    retry = pl.REGIST_NEW[pl.REGIST_NEW.index("for(int psrelay_try"):]
    assert "psrelay_try <= 2" in retry and "chiaki_regist_start(&regist," in retry
    assert "if(session->should_stop)\n\t\t\t\tbreak;" in retry  # the user ending it still wins
    assert retry.index("chiaki_regist_start") < retry.index("CHIAKI_QUIT_REASON_PSN_REGIST_FAILED) /* PSRelay: keep the real reason */")
    # v2.16 (ponytail audit 4): a stop the app asked for is never undone by
    # the retry (stopping cancels the registration, which libchiaki reports
    # as PSN_REGIST_FAILED, and the retry used to clear should_stop).
    assert "psrelay_stop_asked_for != session" in retry[:retry.index("\n")]
    assert "psrelay_stop_asked_for = session;" in pl.STOP_FLAG_SET_NEW
    assert pl.STOP_FLAG_SET_NEW.index("should_stop = true") < pl.STOP_FLAG_SET_NEW.index("psrelay_stop_asked_for = session")
    assert "psrelay_stop_asked_for = NULL" in pl.STOP_FLAG_RESET_NEW


def test_psn_reconnect_attempts_after_a_drop_back_off_and_get_their_own_allowance():
    # 6 Dec 14:17-14:21: drop, drop, a PSN registration that failed, a
    # reconnect 8 s later the PS5 never answered: "Gave up". Now failed
    # reconnect attempts after a drop wait 15, 30, 45 s through PSN and don't
    # use up the drop allowance.
    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import State, Watchdog

    class Clock:
        t = 0.0
        def __call__(self):
            return self.t

    class P:
        def __init__(self, clock, video_at, exit_at):
            self.clock, self.start, self.video_at, self.exit_at = clock, clock(), video_at, exit_at
            self.killed = False
        def poll(self):
            if self.killed:
                return -9
            return 2 if self.clock() - self.start >= self.exit_at else None
        def inbound_bytes(self):
            return None
        def is_hung(self):
            return False
        @property
        def video_started(self):
            return self.video_at is not None and self.clock() - self.start >= self.video_at

    clock = Clock()
    plan = [(5, 60), (5, 60), (None, 20), (None, 20), (None, 20), (5, 1e9)]  # (picture at, exit at)
    launched = []

    def launch():
        v, e = plan.pop(0)
        p = P(clock, v, e)
        launched.append(clock.t)
        return p

    wd = Watchdog(WatchdogSettings(max_recoveries=3, recovery_window_s=600), launch, lambda p: setattr(p, "killed", True),
                  clock=clock, video_signal_only=True)
    wd.min_retry_s = 4.0
    wd.start()
    while clock.t < 900 and wd.status.state != State.FAILED and plan:
        clock.t += 0.5
        wd.tick()
    while clock.t < 1000:
        clock.t += 0.5
        wd.tick()
    assert wd.status.state == State.STREAMING, wd.status.history
    gaps = [b - a for a, b in zip(launched, launched[1:])]
    # each failed attempt (20 s) waits 10, then 20, then 20 s (v1.76); the fourth try plays
    assert gaps[2] == 20 + 10 and gaps[3] == 20 + 20 and gaps[4] == 20 + 20, gaps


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


def test_the_engine_deletes_its_psn_session_before_exiting():
    # 6 Dec 15:15 (v1.71): after back-to-back reconnects PSN refused the hole
    # punch accept with HTTP 403. The 4 s reaper had ended earlier engines
    # before libchiaki deleted their PSN session (in chiaki_session_fini, last).
    src = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
    assert "int wait_ms = psn_session_used ? 9000 : 4000;" in src
    i = src.index("chiaki_holepunch_session_fini(session.holepunch_session);")
    assert src.index("chiaki_session_join(&session);") < i < src.index("WakeAllConditionVariable(&dq_cond);")
    assert "session.holepunch_session = NULL;" in src[i:i + 200]
