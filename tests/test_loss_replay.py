"""Burst-loss replay (scripts/loss_replay.py): a stream under bursty Wi-Fi
loss (10-20% bursts, 90-130 ms round trip), played through the engine's real
hold_decide() and libchiaki's real loss-report filter.

The passing tests pin behaviour PSRelay relies on today. The xfail(strict)
ones are known gaps (project notes, 5 Dec): they fail now, and once a fix
makes them pass, pytest reports XPASS as a failure so the marker gets removed
and the check starts guarding the fix.
"""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("loss_replay", ROOT / "scripts" / "loss_replay.py")
lr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lr)

pytestmark = pytest.mark.skipif(not lr.compiler(), reason="needs a C compiler")
SEEDS = [1, 2, 3, 4, 5]


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    return lr.build(tmp_path_factory.mktemp("loss_replay"))


def runs(sim, *args):
    return [lr.run(sim, list(args), s) for s in SEEDS]


def test_replay_is_deterministic(sim):
    a = lr.run(sim, ["scenario=wifi_bursts"], 7)
    b = lr.run(sim, ["scenario=wifi_bursts"], 7)
    assert a == b
    assert lr.run(sim, ["scenario=wifi_bursts"], 8) != a


def test_clean_link_keeps_the_asked_bitrate_and_never_asks_for_keyframes(sim):
    for r in runs(sim, "scenario=clean"):
        assert r["cuts"] == 0 and r["end_mbps"] == pytest.approx(r["asked_mbps"])
        assert r["idr_sent"] == 0
        assert r["episodes_open"] == 0


@pytest.mark.parametrize("args", [a for _, a in lr.RUNS], ids=[l for l, _ in lr.RUNS])
def test_engine_rules_hold_under_every_scenario(sim, args):
    for r in runs(sim, *args):
        # Smart recovery never hides a frame past its cap (250 ms Smart,
        # 500 ms Strong). (freeze_max_ms can be longer: frames lost outright
        # leave nothing to show either.)
        assert r["hold_max_ms"] <= r["hold_cap_ms"], r
        # request_idr_limited: at most one keyframe request a second.
        assert r["idr_sent"] <= r["duration_s"], r
        # hold_decide doesn't ask for a keyframe in the first second of damage
        # while packets are still being lost (its burst would likely be lost
        # too, and a short burst heals by itself). Asking later in a long burst
        # is allowed: without it the picture stays damaged until loss stops.
        # (The request goes out with the next decoded frame, so a loss in
        # between can still precede it: idr_sent_mid_loss, reported only.)
        assert r["idr_asks_mid_loss"] == 0, r


def test_short_wifi_bursts_recover_within_a_couple_of_round_trips(sim):
    # Regression guard (today: p95 0.7-1.1 s, max 1.5 s over these seeds).
    for r in runs(sim, "scenario=wifi_bursts"):
        assert r["episodes"] > 10, r
        assert r["episodes_open"] == 0, r
        assert r["recovery_p95_ms"] < 1500, r
        assert r["recovery_max_ms"] < 2500, r


def test_strong_recovery_hides_more_smear_than_smart(sim):
    smart = runs(sim, "scenario=wifi_bursts")
    strong = runs(sim, "scenario=wifi_bursts", "recovery=2")
    assert sum(r["smear_s"] for r in strong) < sum(r["smear_s"] for r in smart)


@pytest.mark.xfail(strict=True, reason="known gap: hold_decide asks for a keyframe only after 400 ms without loss, "
                   "so a sustained burst gets none until it ends")
def test_a_sustained_burst_gets_a_keyframe_while_it_lasts(sim):
    # The PS5 ignoring corrupt-frame reports (reref=0): only a keyframe heals.
    # 8 s at 15% loss: today the picture stays damaged ~6.7-8.5 s.
    for r in runs(sim, "scenario=sustained_burst", "reref=0"):
        assert r["recovery_max_ms"] < 3000, r


@pytest.mark.xfail(strict=True, reason="known gap: the v1.64 floor still reports windows with >=15% loss, "
                   "so 10-20% bursts cut the bitrate below half of what was asked")
def test_bursty_loss_does_not_cut_the_bitrate_below_half(sim):
    for r in runs(sim, "scenario=congested"):
        assert r["min_mbps"] * 2 >= r["asked_mbps"], r


def test_a_stream_log_replays(sim, tmp_path):
    # Two STATS lines in the engine's format (psrelay_engine.c, say("STATS ...")).
    line = ("[psrelay] STATS fps=59.9 mbps=12.1 loss={loss} lost=0 net_lost=0 local_drop=0 rtt_ms={rtt} decode=hw "
            "res=1920x1080 jitter_ms=1.2 pacing_ms=0.0\n")
    log = line.format(loss="0.0000", rtt="91.0") + line.format(loss="0.1500", rtt="128.5") + line.format(loss="0.0000", rtt="93.0")
    trace = lr.trace_from_log(log)
    assert trace.splitlines() == ["0.0 0.0000 91.0", "5.0 0.1500 128.5", "10.0 0.0000 93.0"]
    p = tmp_path / "trace.txt"
    p.write_text(trace)
    r = lr.run(sim, [f"trace={p}"], 1)
    assert r["duration_s"] == 15 and r["frames_lost"] > 0 and r["episodes_open"] == 0


def test_report_writes_markdown_and_json(tmp_path):
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert lr.main(["--markdown", str(md), "--json", str(js), "--seeds", "1"]) == 0
    assert "| wifi_bursts |" in md.read_text()
    assert set(json.loads(js.read_text())) == {l for l, _ in lr.RUNS}
