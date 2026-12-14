"""Burst-loss replay (scripts/loss_replay.py): a stream under bursty Wi-Fi
loss (10-20% bursts, 90-130 ms round trip), played through the engine's real
hold_decide() and libchiaki's real loss-report filter.

The tests pin behaviour PSRelay relies on, including keyframes during a
sustained burst and the bitrate hard floor (30% of the asked rate).
"""
import importlib.util
import json
import subprocess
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
        # Smart recovery never hides a frame past its cap (100 ms Smart,
        # 250 ms Strong, since v1.84). (freeze_max_ms can be longer: frames lost outright
        # leave nothing to show either.)
        assert r["hold_max_ms"] <= r["hold_cap_ms"], r
        # request_idr_limited: at most one keyframe request a second.
        assert r["idr_sent"] <= r["duration_s"], r
        # hold_decide doesn't ask for a keyframe in the first 700 ms of damage
        # (1 s before v1.84) while packets are still being lost (its burst would likely be lost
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


def test_strong_recovery_holds_no_longer_than_smart(sim):
    # v1.86: Strong's hold is Smart's 100 ms (it was 500, then 250: 7 Dec on
    # Strong, 38 lost packets froze 255 frames). Strong still tells the PS5
    # more of the loss; the frozen time is the same.
    smart = runs(sim, "scenario=wifi_bursts")
    strong = runs(sim, "scenario=wifi_bursts", "recovery=2")
    assert sum(r["freeze_s"] for r in strong) <= sum(r["freeze_s"] for r in smart) + 1e-6
    assert all(r["hold_max_ms"] <= 100.0 for r in strong)


def test_a_sustained_burst_gets_a_keyframe_while_it_lasts(sim):
    # The PS5 ignoring corrupt-frame reports (reref=0): only a keyframe heals.
    # 8 s at 15% loss: before hold_decide asked for keyframes during loss the
    # picture stayed damaged ~6.7-8.5 s. (v1.70-v1.71 asked every 1-1.5 s and
    # stayed under 3 s; v1.72 asks every 2.5-3 s, so a lost keyframe costs more.)
    for r in runs(sim, "scenario=sustained_burst", "reref=0"):
        assert r["recovery_max_ms"] < 5500, r


def test_bursty_loss_never_cuts_the_bitrate_below_the_hard_floor(sim):
    # The hard floor: never below 30% of the asked rate, however bursty the loss.
    for r in runs(sim, "scenario=congested"):
        assert r["min_mbps"] >= 0.3 * r["asked_mbps"] - 1e-6, r


def test_on_and_off_loss_gets_keyframes(sim):
    # 6 Dec 14:17 (v1.70 on a PS5): Wi-Fi loss came and went for ~15 s, clean
    # frames between damaged ones ended each damage episode before it lasted
    # the 1 s hold_decide waits mid-loss, and no keyframe was ever asked for
    # (0 here with v1.70's hold_decide).
    # When only a keyframe heals (reref=0) it keeps asking. When the PS5's
    # re-referencing heals the smears, at most half the frames are damaged and
    # v1.72 doesn't add keyframe bursts on top (v1.71 asked ~7 times here;
    # v1.84, asking 700 ms into mid-loss damage, up to 3).
    for r in runs(sim, "scenario=spiral_1417", "reref=0"):
        assert r["idr_sent"] >= 3, r
        assert r["reconnects"] == 0, r
    for r in runs(sim, "scenario=spiral_1417"):
        assert r["idr_sent"] <= 3, r
        assert r["episodes_open"] == 0 and r["reconnects"] == 0, r


def test_keyframe_asks_are_spaced_a_few_seconds_apart(sim):
    # 6 Dec 15:16-15:25 (v1.71): 61 keyframe requests in 9.5 minutes, several
    # within a few seconds at 1-5% loss. Now at most one every 2.5 s.
    for args in (["scenario=congested"], ["scenario=wifi_bursts", "reref=0"], ["scenario=cliff_1419"]):
        for r in runs(sim, *args):
            assert r["idr_sent"] <= r["duration_s"] / 2.5 + 1, r


def test_frames_that_all_fail_get_keyframes_instead_of_a_reconnect(sim):
    # 6 Dec 14:19: ~75% loss at once, every frame failed, so none reached the
    # decoder. v1.70 asked for no keyframe and took it for a dead link: it
    # reconnected after 6 s (a minute without a picture through PSN, and the
    # reconnect failed). Frames still arriving now count, and keyframes are
    # asked for from 1 s in; a 10 s outage heals without a reconnect.
    for r in runs(sim, "scenario=cliff_1419"):
        assert r["reconnects"] == 0, r
        assert r["idr_sent_starved"] >= 3, r  # 1 s in, then every 2.5-3 s (v1.72)
        assert r["episodes_open"] == 0, r
        assert r["recovery_max_ms"] < 10000 + 2000, r


def test_short_blackouts_are_ridden_out_instead_of_reconnecting(sim):
    # 6 Dec 15:47-16:02 path test: the route to the PS5 went silent for 7-16 s
    # about every 50-60 s, stream or not. v1.71 reconnected 6 s into each one
    # (25-65 s without a picture through PSN). v1.72 keeps the session through
    # up to 20 s of silence and asks for a keyframe as frames come back.
    for r in runs(sim, "scenario=blackouts_1547"):
        assert r["silences"] >= 4 and r["reconnects"] == 0, r
        assert r["after_silence_max_ms"] < 1000, r  # a round trip and a keyframe
        assert r["episodes_open"] == 0, r
    for r in runs(sim, "scenario=blackouts_1547", "silence=6"):
        assert r["reconnects"] >= 4 and r["blackout_s"] > 100, r


def test_a_link_that_stays_dead_still_reconnects(sim):
    # Nothing arrives at all (100% loss) for 30 s: reconnects after 20 s of
    # silence (v1.72; 6 s before).
    r = lr.run(sim, ["scenario=cliff_1419", "duration=60"], 1)
    assert r["reconnects"] == 0
    p = sim.parent / "dead.txt"
    p.write_text("0 0 90\n20 1.0 90\n50 0 90\n")
    r = lr.run(sim, [f"trace={p}"], 1)
    assert r["reconnects"] >= 1 and r["idr_sent_starved"] == 0, r


FILTER_MAIN = r"""
int main(int argc, char **argv)
{
  /* the PS5 at the asked rate; a pattern of 200 ms reports: L lossy (5%), C clean */
  psrelay_cc_asked_kbps = 40000; psrelay_cc_target_kbps = 38834;
  const char *pat = argv[1];
  int first = -1;
  for(int i = 0; pat[i]; i++)
  {
    uint64_t lost = pat[i] == 'L' ? 30 : 0;
    if(psrelay_report_loss(600 - lost, lost, lost) && first < 0) first = i;
  }
  printf("%d\n", first);
  return 0;
}
"""


def test_on_and_off_loss_is_told_to_the_ps5_but_a_blip_is_not(tmp_path):
    pl = lr._patch_module()
    report = pl.CC_FN_NEW[: -len(pl.CC_FN_OLD)]
    c = tmp_path / "f.c"
    c.write_text("#include <stdio.h>\n#include <stdint.h>\n" + report + FILTER_MAIN)
    exe = tmp_path / "f"
    subprocess.run([lr.compiler(), "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c)], check=True)
    first = lambda pat: int(subprocess.run([str(exe), pat], capture_output=True, text=True, check=True).stdout)
    # One clean report in each second: v1.70 never told this (5 in a row needed).
    assert 0 <= first("LLLCLLLLCLLLLC") <= 5
    assert first("LLLLL") == 4  # lasting loss: told after 1 s, as before
    assert first("LLLCCCCCLLLCCCCC") == -1  # short bursts stay held back
    assert first("LCLCLCLCLCLC") == -1  # every other report: not lasting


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
    assert set(json.loads(js.read_text())) == ({l for l, _ in lr.RUNS} | {"climb: " + c[0] for c in lr.CLIMB_RUNS}
                                               | {"matrix: " + m[0] for m in lr.MATRIX})
    assert "## Network-impairment matrix" in md.read_text() and "Over limit" not in md.read_text()
    assert "## Climb-back after a loss episode" in md.read_text()


# ---- v1.71: climb-back after a loss episode (auto refresh on both platforms)

def climb(sim, label):
    _, args, refresh, quiet_at = next(r for r in lr.CLIMB_RUNS if r[0].startswith(label))
    return [lr.climb_back(sim, args, s, refresh, quiet_at) for s in SEEDS]


def test_cut_then_clean_holds_the_target_back_when_the_ps5_never_climbs(sim):
    for r in climb(sim, "no climb, no refresh"):
        assert r["restored_share"] == 0 and r["held_low_s"] > 800
        # the hard floor keeps it at or above 30% of the asked bitrate, but under the
        # refresh's 60%
        assert 0.3 * 38.8 <= r["low_target_mbps"] < 0.6 * 38.8


def test_auto_refresh_restores_within_ten_minutes_in_steady_play(sim):
    for r in climb(sim, "no climb + auto refresh, steady play"):
        # (+15: the watch's 10 minutes start at its first sample with the target
        # held, which can come a few 5 s samples after the last loss report)
        assert r["restored_share"] == 1 and r["held_low_s"] <= 600 + lr.REFRESH_COST_S + 15


def test_auto_refresh_takes_a_quiet_moment_after_two_clean_minutes(sim):
    for r in climb(sim, "no climb + auto refresh, a menu"):
        assert r["restored_share"] == 1 and 120 <= r["held_low_s"] <= 140


def test_timeline_samples_every_5_s(sim):
    r = lr.run(sim, ["scenario=cut_then_clean", "timeline=1", "climb=0"], 1)
    tl = r["timeline"]
    assert [s[0] for s in tl[:3]] == [5, 10, 15] and len(tl) == 191
    assert all(b[3] >= a[3] for a, b in zip(tl, tl[1:]))  # loss reports only add up


# ---- v1.83: network-impairment matrix (random loss, jitter, RTT spikes, caps)

@pytest.mark.parametrize("label,args,limits", lr.MATRIX, ids=[m[0] for m in lr.MATRIX])
def test_impairment_matrix_stays_within_its_limits(sim, label, args, limits):
    res = runs(sim, *args)
    assert lr.matrix_failures(label, limits, res) == []
    for r in res:  # the engine's own rules hold here too
        assert r["hold_max_ms"] <= r["hold_cap_ms"], r
        assert r["idr_sent"] <= r["duration_s"], r


def test_matrix_limits_catch_a_regression():
    r = {"seed": 1, "asked_mbps": 40.0, "reconnects": 2, "min_mbps": 10.0}
    bad = lr.matrix_failures("x", {"max": {"reconnects": 1}, "min": {"min_mbps": lr.FLOOR}}, [r])
    assert bad == ["x seed 1: reconnects 2 > 1", "x seed 1: min_mbps 10 < 12"]


def test_impairments_are_off_unless_asked(sim):
    # The new link models draw nothing from the random stream unless used, so
    # the scenarios above replay exactly as before.
    a = lr.run(sim, ["scenario=wifi_bursts"], 3)
    b = lr.run(sim, ["scenario=wifi_bursts", "loss=-1", "cap=0", "jitter=0", "spikes=0", "autobitrate=0"], 3)
    assert a == b and a["queue_lost"] == 0 and a["rtt_spikes"] == 0


def test_a_cap_below_the_floor_lets_the_bitrate_follow_it(sim):
    # A 10 Mbps bottleneck under a 38.8 Mbps stream: the 30% floor (11.6) is
    # above what the line carries, so before v1.83 the PS5 was held at ~12.6
    # Mbps and every frame failed until a reconnect (7,600-10,800 frames lost,
    # two reconnects). Loss of 10-85% in every report for 5 s now gets through
    # (v1.85: measured before libchiaki's 5% cap; v1.83 read it after, so on a
    # real PS5 the rule never fired).
    for r in runs(sim, "scenario=clean", "duration=300", "cap=10", "capat=60", "autobitrate=1"):
        assert r["end_mbps"] < 0.3 * r["asked_mbps"], r
        assert r["late_frames_lost"] <= 30 and r["reconnects"] <= 1, r


def test_autobitrate_model_matches_the_app():
    import re
    import sys
    sys.path.insert(0, str(ROOT))
    from psrelay.core import autobitrate as ab
    src = (ROOT / "tests" / "loss_replay" / "sim.c").read_text()
    val = lambda n: float(re.search(rf"#define {n} ([0-9.]+)", src).group(1))
    assert val("AB_STEP_KBPS") == ab.STEP * 1000 and val("AB_FLOOR_KBPS") == ab.FLOOR * 1000
    assert val("AB_HEADROOM") == ab.HEADROOM and val("AB_MEASURE_SAMPLES") == ab.MEASURE_SAMPLES


FLOOR_MAIN = r"""
#include <stdlib.h>
int main(int argc, char **argv)
{
  /* the PS5 held at the hard floor (12.6 of 38.8 Mbps); argv[1] reports of
     argv[2] percent loss each; prints the first one told (-1: none) */
  psrelay_cc_asked_kbps = 38800; psrelay_cc_target_kbps = 12600;
  int n = atoi(argv[1]), pct = atoi(argv[2]), first = -1;
  for(int i = 0; i < n; i++)
  {
    uint64_t lost = (uint64_t)(600 * pct / 100), told = lost > 30 ? 30 : lost; /* libchiaki's 5% cap */
    if(psrelay_report_loss(600 - told, told, lost) && first < 0) first = i;
  }
  printf("%d\n", first);
  return 0;
}
"""


def test_the_floor_gives_way_only_to_a_bottleneck(tmp_path):
    pl = lr._patch_module()
    report = pl.CC_FN_NEW[: -len(pl.CC_FN_OLD)]
    c = tmp_path / "floor.c"
    c.write_text("#include <stdio.h>\n#include <stdint.h>\n" + report + FLOOR_MAIN)
    exe = tmp_path / "floor"
    subprocess.run([lr.compiler(), "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c)], check=True)
    first = lambda n, pct: int(subprocess.run([str(exe), str(n), str(pct)], capture_output=True, text=True, check=True).stdout)
    assert first(24, 25) == -1  # under 5 s: the floor holds
    assert first(40, 25) == 24  # 25% in every report for 5 s: told
    assert first(40, 5) == -1  # FEC-sized loss: the floor holds
    assert first(40, 80) == 24  # libchiaki caps what it tells at 5%: the rule reads the measured loss
    assert first(40, 90) == -1  # nearly nothing gets through (a blackout): the floor holds


def test_every_engine_keyframe_ask_goes_through_the_replayed_rules():
    """v2.16 (ponytail audit 2): the engine asks the PS5 for a keyframe only
    when hold_decide or picture_watch set want_idr (the rules this replay
    runs). A direct ask after a rejected frame skipped hold_decide's wait and
    used up the 2.5 s slot, so the replay's timing didn't match the engine."""
    import re

    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    body = src[src.index("static DWORD WINAPI decode_thread"):src.index("static DWORD WINAPI upnp_thread_func")]
    calls = [m.start() for m in re.finditer(r"request_idr_limited\(\);", body)]
    assert calls, "decode thread no longer asks for keyframes"
    for at in calls:
        line_before = body[:at].rstrip().rsplit("\n", 1)[-1]
        assert "atomic_exchange(&want_idr, false)" in line_before, line_before
    # everywhere else in the engine only sets want_idr
    assert src.count("request_idr_limited();") == len(calls)


def test_the_decode_queue_drops_only_frames_that_waited_too_long(tmp_path):
    """v2.16 (ponytail audit 6): the engine's decode-queue rule, compiled on
    its own. A burst of fresh frames (after a Wi-Fi hiccup) is decoded, not
    dropped; frames that waited past DECODE_LATE_MS are dropped (and a keyframe
    asked for); the storage limit always drops."""
    import re
    import shutil

    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    part = re.search(r"// DECODE_FLUSH_BEGIN.*?// DECODE_FLUSH_END", src, re.S).group(0)
    main = r"""
int main(void)
{
  if(decode_fell_behind(20, 1000.0, 1010.0)) { puts("burst of fresh frames dropped"); return 1; }
  if(!decode_fell_behind(DECODE_BACKLOG, 1000.0, 1000.0 + DECODE_LATE_MS + 1)) { puts("late backlog kept"); return 1; }
  if(decode_fell_behind(DECODE_BACKLOG - 1, 1000.0, 5000.0)) { puts("a few late frames dropped"); return 1; }
  if(decode_fell_behind(DECODE_BACKLOG, 1000.0, 1000.0 + DECODE_LATE_MS)) { puts("dropped at exactly the limit"); return 1; }
  if(!decode_fell_behind(DECODE_QUEUE, 1000.0, 1000.0)) { puts("storage overflow kept"); return 1; }
  puts("OK");
  return 0;
}
"""
    c = tmp_path / "t.c"
    c.write_text("#include <stdio.h>\n#include <stdbool.h>\n" + part + "\n" + main, encoding="utf-8")
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-o", str(exe), str(c)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
    # the engine's queue uses this rule
    assert "if(decode_fell_behind(dq_len," in src
