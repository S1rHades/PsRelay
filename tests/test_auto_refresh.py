"""v1.64: PSRelay brings the PS5's bitrate back up by itself.

4 Dec 14:59 (v1.61): lasting loss from other Wi-Fi traffic (round trip 91 ->
~130 ms) made the PS5 cut 38.8 -> 9.1 Mbps in 90 s, later to 2.6 Mbps, and it
never climbed back in 5+ minutes of zero loss. The user's requirement: it
should fix itself, without them reconnecting."""

from psrelay.core.report import StreamReport, TargetRecoveryWatch, parse_stats


def st(target, mbps=10.0, rtt=91.0, sent=0):
    return {"ps_target": target, "mbps": mbps, "rtt_ms": rtt, "loss_sent": sent, "net_lost": 0}


def feed(w, seq):
    return [w.feed(s) for s in seq]


def test_stuck_low_with_a_clean_network_refreshes_at_a_quiet_moment():
    w = TargetRecoveryWatch(40000)
    # Full rate: nothing to do.
    assert not any(feed(w, [st(38834, 30)] * 40))
    # The loss episode: loss reported, round trip up, the PS5 cutting.
    assert not any(feed(w, [st(t, 9, 131, sent=i + 1) for i, t in enumerate((26614, 20586, 15251, 11804, 9123))]))
    # Afterwards: no loss reported, round trip back to 91, target ~7.5 Mbps, in play (5-7 Mbps).
    assert not any(feed(w, [st(7449, 6, 91, sent=5)] * 30))      # 2.5 min, never quiet: keeps waiting
    # A menu: little video for 10 s -> refresh, once.
    told = feed(w, [st(7449, 0.8, 92, sent=5)] * 4)
    assert told == [False, True, False, False]


def test_waits_no_longer_than_ten_minutes_for_a_quiet_moment():
    w = TargetRecoveryWatch(40000)
    feed(w, [st(38834, 30)] * 4)
    told = feed(w, [st(9123, 8, 91)] * 130)                    # 10 min 50 s of steady play
    assert told.count(True) == 1 and told.index(True) == 119   # at 600 s


def test_no_refresh_while_the_network_is_still_bad():
    # Loss still being reported, or the round trip still raised (other traffic): wait.
    w = TargetRecoveryWatch(40000)
    feed(w, [st(38834, 30)] * 4)
    assert not any(feed(w, [st(9123, 1, 91, sent=i) for i in range(200)]))
    w = TargetRecoveryWatch(40000)
    feed(w, [st(38834, 30, 91)] * 4)
    assert not any(feed(w, [st(9123, 1, 129)] * 200))
    # A brief rise inside the normal range (122 ms against 91) is fine.
    w = TargetRecoveryWatch(40000)
    feed(w, [st(38834, 30, 91)] * 4)
    assert any(feed(w, [st(9123, 1, 122)] * 30))


def test_no_refresh_when_the_target_is_fine_or_unknown():
    w = TargetRecoveryWatch(40000)
    assert not any(feed(w, [st(26614, 1)] * 200))    # 66% of asked: not held back
    assert not any(feed(w, [st(0, 1)] * 200))        # the PS5 hasn't reported one
    assert not any(feed(w, [{"mbps": 1.0}] * 200))   # an older engine without ps_target


def test_no_refresh_while_the_target_climbs_back_by_itself():
    # 7 Dec 14:36 (v1.76, PSN): v1.76 refreshed at the last line, mid-climb,
    # and the fresh PSN connect failed three times.
    from tests.test_target_recovery_parity import DEC7_1436

    w = TargetRecoveryWatch(25000)
    told = [w.feed({"ps_target": t, "mbps": m, "loss_sent": s, "rtt_ms": r}) for t, m, s, r in DEC7_1436]
    assert not any(told) and w.climbing()
    # v1.80 at 14:48: about +1 Mbps a minute, all the way back to 19.4 of 20.
    w = TargetRecoveryWatch(20000)
    feed(w, [st(19417, 15)] * 4)
    climb = [st(8459 + 85 * i, 1.0 if i % 20 < 3 else 6.0, 86) for i in range(130)]
    assert not any(feed(w, climb))


def test_a_climb_that_stalls_low_still_refreshes():
    w = TargetRecoveryWatch(30000)
    feed(w, [st(29000, 20, 85)] * 4)
    assert not any(feed(w, [st(9000 + 200 * i, 0.5, 86) for i in range(30)]))  # quiet, but climbing
    told = feed(w, [st(14800, 0.5, 86)] * 20)
    assert told.count(True) == 1 and told.index(True) == 8                      # no longer climbing: now


def test_wobbles_are_not_a_climb():
    # 4 Dec: +-5% wobbles around 7.5 of 40 Mbps for 5 minutes: still stuck.
    w = TargetRecoveryWatch(40000)
    feed(w, [st(38834, 30)] * 4)
    told = feed(w, [st(7449 + (350 if i % 3 else -350), 0.8, 91) for i in range(40)])
    assert told.count(True) == 1


def test_a_new_engine_run_starts_over():
    w = TargetRecoveryWatch(40000)
    feed(w, [st(38834, 30)] + [st(9000, 0.5)] * 30)
    assert w.told
    w.reset()
    assert not w.told and w.low_s == 0


def test_older_engines_fall_back_to_network_loss():
    w = TargetRecoveryWatch(40000)
    seq = [{"ps_target": 9000, "mbps": 0.5, "rtt_ms": 91, "net_lost": n} for n in range(0, 300, 10)]
    assert not any(feed(w, seq))                    # still losing
    seq = [{"ps_target": 9000, "mbps": 0.5, "rtt_ms": 91, "net_lost": 300}] * 30
    assert any(feed(w, seq))


def test_stats_carry_the_loss_sent_and_the_summary_counts_refreshes():
    line = "STATS fps=60 mbps=8 loss=0 lost=0 net_lost=0 rtt_ms=91 ps_target=7449 loss_held=40 loss_sent=12"
    assert parse_stats(line)["loss_sent"] == 12
    r = StreamReport("PS5")
    r.feed_line("AUTOREFRESH target=7449 asked=40000")
    assert r.summary()["auto_refreshes"] == 1


class _Session:
    """Just what StreamSession._watch_ceiling uses."""

    def __init__(self):
        from psrelay.core.report import RateCeilingWatch

        self.events, self.sent = [], []
        self.on_event = self.events.append
        self.send = self.sent.append
        self.report = StreamReport("PS5")
        self._ceiling = RateCeilingWatch()
        self._recovery = TargetRecoveryWatch(40000)
        self._auto_refreshes = []


def _stats_line(target, mbps):
    return f"STATS fps=60 mbps={mbps} loss=0 lost=0 net_lost=0 rtt_ms=91 ps_target={target} loss_sent=0"


def test_the_session_refreshes_itself_at_most_three_times_ten_minutes_apart(monkeypatch):
    from psrelay.core import runner

    S = runner.StreamSession
    s = _Session()
    for name in ("auto_refresh_allowed", "_watch_ceiling", "AUTO_REFRESH_MAX", "AUTO_REFRESH_GAP_S", "CEILING_NOTE",
                 "_refresh_if_line_clean"):
        setattr(_Session, name, getattr(S, name))
    _Session._background = lambda self, fn, *a: fn(*a)
    monkeypatch.setattr(runner.linecheck, "measure", lambda: 0.0)  # a clean internet line
    clock = [1000.0]
    monkeypatch.setattr(runner.time, "monotonic", lambda: clock[0])

    def stuck_run():
        s._watch_ceiling("READY")
        for _ in range(40):
            s._watch_ceiling(_stats_line(7449, 0.5))

    stuck_run()
    assert s.events == [{"type": "auto_refresh"}] and s.report.auto_refreshes == 1
    clock[0] += 300                       # 5 min later stuck again: too soon, says so instead
    stuck_run()
    assert len(s.events) == 1 and s.sent and s.sent[-1].startswith("NOTE ")
    for _ in range(2):
        clock[0] += 601
        stuck_run()
    assert len(s.events) == 3
    clock[0] += 601
    stuck_run()                           # a 4th: no, the network keeps failing
    assert len(s.events) == 3


def test_the_app_reconnects_on_an_auto_refresh():
    from pathlib import Path

    app = (Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    i = app.index('if evt.get("type") == "auto_refresh"')
    assert "self.api.reconnect(" in app[i:i + 300] and "not self.cc_open" in app[i:i + 300]


def test_no_refresh_while_this_pcs_internet_is_losing_packets(monkeypatch):
    # v1.86: 7 Dec 21:24 a refresh on a line losing packets cost 36 s without a picture.
    from psrelay.core import runner

    S = runner.StreamSession
    s = _Session()
    for name in ("auto_refresh_allowed", "_watch_ceiling", "AUTO_REFRESH_MAX", "AUTO_REFRESH_GAP_S", "CEILING_NOTE",
                 "_refresh_if_line_clean"):
        setattr(_Session, name, getattr(S, name))
    _Session._background = lambda self, fn, *a: fn(*a)
    loss = [9.0]
    monkeypatch.setattr(runner.linecheck, "measure", lambda: loss[0])
    s._watch_ceiling("READY")
    for _ in range(40):
        s._watch_ceiling(_stats_line(7449, 0.5))
    assert s.events == [] and s.report.auto_refreshes == 0
    assert not s._recovery.told  # watched again: a full window before the next try
    loss[0] = 0.0
    for _ in range(40):
        s._watch_ceiling(_stats_line(7449, 0.5))
    assert s.events == [{"type": "auto_refresh"}]
