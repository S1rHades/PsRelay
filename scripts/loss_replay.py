"""Burst-loss replay: measure keyframe recovery and bitrate behaviour under
bursty Wi-Fi loss (10-20% bursts, 90-130 ms round trip) without a PS5.

Builds tests/loss_replay/sim.c together with the engine's real
hold_decide() (engine/psrelay_engine.c) and libchiaki's real loss-report
filter (scripts/patch_libchiaki.py, CC_FN_NEW), runs the scenarios over a few
fixed seeds and prints a table (Markdown with --markdown).

  python scripts/loss_replay.py                  # every scenario, 5 seeds
  python scripts/loss_replay.py --markdown out.md --json out.json
  python scripts/loss_replay.py --log stream.log # replay a real stream log's
                                                 # loss and RTT (STATS lines)

v1.83 adds a network-impairment matrix (MATRIX): random loss, jitter, round
trip spikes and a bandwidth cap that starts mid-stream, each with limits that
CI fails on (tests/test_loss_replay.py), so a change to the recovery or the
loss reports that makes any of them worse is caught before a release.

v1.71 adds a climb-back table: a minute of congestion, then 15 clean
minutes, with the PS5 that never climbs back after a cut (as logged 4 Dec)
and the auto refresh's real watch (psrelay/core/report.py
TargetRecoveryWatch, which Android TV's TargetRecovery.kt matches) fed the
simulated STATS every 5 s: how long the bitrate stays held back.

Needs a C compiler (gcc or cc). See tests/test_loss_replay.py for what CI
checks.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# v1.84: Smart holds the last good picture ~100 ms (was 250) and then shows
# the damaged frames, as PXPlay does: frozen time (freeze_s) halves and smear
# time grows, so the bursts row limits both.
# (label, sim arguments). Recovery 1 is Smart (the default), 2 is Strong;
# reref=0 is the pessimistic PS5 that ignores corrupt-frame reports, so only a
# keyframe heals a damaged picture.
RUNS = [
    ("clean", ["scenario=clean"]),
    ("wifi_bursts", ["scenario=wifi_bursts"]),
    ("wifi_bursts strong", ["scenario=wifi_bursts", "recovery=2"]),
    ("wifi_bursts no-reref", ["scenario=wifi_bursts", "reref=0"]),
    ("sustained_burst", ["scenario=sustained_burst"]),
    ("sustained_burst no-reref", ["scenario=sustained_burst", "reref=0"]),
    ("congested", ["scenario=congested"]),
    # 6 Dec 2026, the first v1.70 test on a PS5 (PSN, 30 fps, 1 FEC unit per frame):
    ("spiral_1417", ["scenario=spiral_1417"]),  # on-and-off loss growing to ~15%
    ("cliff_1419", ["scenario=cliff_1419"]),  # ~75% loss at once for 10 s
    # 6 Dec 15:47 path test: the route blacks out for 7-16 s about every minute
    ("blackouts_1547", ["scenario=blackouts_1547"]),
]
SEEDS = [1, 2, 3, 4, 5]

# The network-impairment matrix (v1.83). Each row: label, sim arguments, and
# limits over every seed: {"max": {measure: highest allowed}, "min": {...}}.
# "floor" in a min is 30% of the asked bitrate (the hard floor). Limits sit
# 25-50% above what v1.83 measures, so they catch a real regression, not
# noise. The cap rows start the cap a minute in (a download on the same line)
# and model the app's Auto bitrate on the reconnect (autobitrate=1).
FLOOR = "floor"
MATRIX = [
    ("random 1%", ["scenario=clean", "duration=180", "loss=0.01", "run=1"],
     {"max": {"reconnects": 0, "episodes_open": 0, "frames_lost": 5}, "min": {"min_mbps": FLOOR}}),
    ("random 3%", ["scenario=clean", "duration=180", "loss=0.03", "run=1"],
     {"max": {"reconnects": 0, "episodes_open": 0, "frames_lost": 20}, "min": {"min_mbps": FLOOR}}),
    ("random 5%, in pairs", ["scenario=clean", "duration=180", "loss=0.05", "run=2"],
     {"max": {"reconnects": 0, "recovery_max_ms": 500, "frames_lost": 300, "idr_sent": 3}, "min": {"min_mbps": FLOOR}}),
    ("jitter 30 ms", ["scenario=clean", "duration=180", "jitter=30"],
     {"max": {"reconnects": 0, "cuts": 0, "recovery_max_ms": 500, "frames_lost": 10}}),
    ("round trip spikes to 250-450 ms", ["scenario=clean", "duration=300", "spikes=1"],
     {"max": {"reconnects": 0, "cuts": 0, "recovery_max_ms": 600, "frames_lost": 10}, "min": {"rtt_spikes": 8}}),
    ("Wi-Fi bursts + spikes + jitter", ["scenario=wifi_bursts", "spikes=1", "jitter=20"],
     {"max": {"reconnects": 0, "episodes_open": 0, "recovery_max_ms": 2500, "smear_s": 13, "freeze_s": 6}, "min": {"min_mbps": FLOOR}}),
    ("cap 20 Mbps from 1 min", ["scenario=clean", "duration=300", "cap=20", "capat=60", "autobitrate=1"],
     {"max": {"reconnects": 1, "late_frames_lost": 30, "recovery_max_ms": 45000, "end_mbps": 20}}),
    ("cap 10 Mbps from 1 min", ["scenario=clean", "duration=300", "cap=10", "capat=60", "autobitrate=1"],
     {"max": {"reconnects": 1, "late_frames_lost": 30, "recovery_max_ms": 80000, "end_mbps": 10, "frames_lost": 6000}}),
    ("cap 8 Mbps from 1 min", ["scenario=clean", "duration=300", "cap=8", "capat=60", "autobitrate=1"],
     {"max": {"reconnects": 1, "late_frames_lost": 30, "recovery_max_ms": 95000, "end_mbps": 8, "frames_lost": 7000}}),
    ("cap 20 Mbps, 250 ms router buffer", ["scenario=clean", "duration=300", "cap=20", "capat=60", "buffer=250", "autobitrate=1"],
     {"max": {"reconnects": 3, "late_frames_lost": 30, "recovery_max_ms": 25000, "end_mbps": 20}}),
    ("cap 15 Mbps, 20 asked", ["scenario=clean", "duration=300", "cap=15", "capat=60", "bitrate=20000", "autobitrate=1"],
     {"max": {"reconnects": 0, "late_frames_lost": 30, "recovery_max_ms": 25000, "end_mbps": 15}}),
]

MATRIX_COLUMNS = [
    ("packet_loss", "pkt loss", "{:.1%}"),
    ("frames_lost", "frames lost", "{:.0f}"),
    ("late_frames_lost", "lost in last third", "{:.0f}"),
    ("recovery_max_ms", "recover max ms", "{:.0f}"),
    ("idr_sent", "IDR sent", "{:.0f}"),
    ("smear_s", "smear s", "{:.1f}"),
    ("min_mbps", "min Mbps", "{:.1f}"),
    ("end_mbps", "end Mbps", "{:.1f}"),
    ("cuts", "cuts", "{:.0f}"),
    ("reconnects", "reconnects", "{:.0f}"),
    ("queue_max_ms", "queue max ms", "{:.0f}"),
]


def matrix_failures(label: str, limits: dict, results: list[dict]) -> list[str]:
    """Every limit a run broke, as readable lines (empty: all within)."""
    bad = []
    for r in results:
        for key, hi in limits.get("max", {}).items():
            if r[key] > hi + 1e-9:
                bad.append(f"{label} seed {r['seed']}: {key} {r[key]:g} > {hi:g}")
        for key, lo in limits.get("min", {}).items():
            lo = 0.3 * r["asked_mbps"] if lo == FLOOR else lo
            if r[key] < lo - 1e-6:
                bad.append(f"{label} seed {r['seed']}: {key} {r[key]:g} < {lo:g}")
    return bad


def matrix_worst(results: list[dict]) -> dict:
    """The worst seed per column (min for min_mbps and end_mbps, max otherwise)."""
    low = {"min_mbps", "end_mbps"}
    return {k: (min if k in low else max)(r[k] for r in results) for k, _, _ in MATRIX_COLUMNS}

COLUMNS = [
    ("packet_loss", "pkt loss", "{:.2%}"),
    ("frames_lost", "frames lost", "{:.0f}"),
    ("episodes", "episodes", "{:.0f}"),
    ("episodes_open", "unhealed", "{:.0f}"),
    ("healed_by_keyframe", "by keyframe", "{:.0f}"),
    ("recovery_p50_ms", "recover p50 ms", "{:.0f}"),
    ("recovery_p95_ms", "recover p95 ms", "{:.0f}"),
    ("recovery_max_ms", "recover max ms", "{:.0f}"),
    ("idr_sent", "IDR sent", "{:.0f}"),
    ("freeze_max_ms", "freeze max ms", "{:.0f}"),
    ("smear_s", "smear s", "{:.1f}"),
    ("smear_max_ms", "smear max ms", "{:.0f}"),
    ("min_mbps", "min Mbps", "{:.1f}"),
    ("end_mbps", "end Mbps", "{:.1f}"),
    ("below_half_s", "s below half", "{:.0f}"),
    ("cuts", "cuts", "{:.0f}"),
    ("reports_held", "reports held", "{:.0f}"),
    ("report_wait_max_ms", "loss told after ms", "{:.0f}"),
    ("starve_max_ms", "no frame max ms", "{:.0f}"),
    ("idr_sent_starved", "IDR while starved", "{:.0f}"),
    ("reconnects", "reconnects", "{:.0f}"),
    ("after_silence_max_ms", "silence->picture max ms", "{:.0f}"),
]


# Climb-back runs: (label, sim arguments, auto refresh on, a menu (little
# video) from this many seconds, or None for steady play).
CLIMB_RUNS = [
    ("PS5 climbs by itself (model)", ["climb=1"], False, None),
    ("no climb, no refresh (Android before v1.71)", ["climb=0"], False, None),
    ("no climb + auto refresh, steady play", ["climb=0"], True, None),
    ("no climb + auto refresh, a menu 3 min in", ["climb=0"], True, 180),
]
# A fresh session at home takes a few seconds (an assumption, not measured
# here); through PSN it can take up to a minute.
REFRESH_COST_S = 5.0
RESTORED = 0.9  # back to 90% of the asked bitrate

CLIMB_COLUMNS = [
    ("held_low_s", "s held back after the loss", "{:.0f}"),
    ("restored_share", "restored", "{:.0%}"),
    ("refreshed_at_s", "refresh at s (after loss)", "{:.0f}"),
    ("low_target_mbps", "target while held Mbps", "{:.1f}"),
]


def climb_back(exe: Path, args: list[str], seed: int, refresh: bool, quiet_at: float | None) -> dict:
    """How long the bitrate stays held back once the network is clean again."""
    sys.path.insert(0, str(ROOT))
    from psrelay.core.report import TargetRecoveryWatch

    r = run(exe, ["scenario=cut_then_clean", "timeline=1", *args], seed)
    tl = r["timeline"]
    asked = r["asked_mbps"] * 1000
    end = tl[-1][0]
    clean = next(tl[i][0] for i in range(len(tl) - 1, -1, -1) if i == 0 or tl[i][3] > tl[i - 1][3])
    restored = next((s[0] for s in tl if s[0] >= clean and s[1] >= asked * RESTORED), None)
    refreshed = None
    if refresh:
        w = TargetRecoveryWatch(int(asked))
        for t, target, mbps, sent, rtt in tl:
            if quiet_at is not None and t >= quiet_at and t >= clean:
                mbps = 0.8
            if w.feed({"ps_target": target, "mbps": mbps, "loss_sent": sent, "rtt_ms": rtt}):
                refreshed = t + REFRESH_COST_S
                break
    done = min(x for x in (restored, refreshed, None) if x is not None) if (restored or refreshed) else None
    low = [s[1] for s in tl if s[0] >= clean and (done is None or s[0] < done)]
    return {"held_low_s": (done if done is not None else end) - clean, "restored_share": 1.0 if done is not None else 0.0,
            "refreshed_at_s": (refreshed - clean) if refreshed is not None else 0.0,
            "low_target_mbps": (min(low) / 1000) if low else asked / 1000}


def _patch_module():
    spec = importlib.util.spec_from_file_location("patch_libchiaki", ROOT / "scripts" / "patch_libchiaki.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sim_source() -> str:
    """sim.c with the real engine and libchiaki code in front of it."""
    engine = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    hold = re.search(r"// HOLD_DECIDE_BEGIN.*?// HOLD_DECIDE_END", engine, re.S)
    if not hold:
        raise SystemExit("HOLD_DECIDE markers missing from engine/psrelay_engine.c")
    watch = re.search(r"// PICTURE_WATCH_BEGIN.*?// PICTURE_WATCH_END", engine, re.S)
    if not watch:
        raise SystemExit("PICTURE_WATCH markers missing from engine/psrelay_engine.c")
    pl = _patch_module()
    if not pl.CC_FN_NEW.endswith(pl.CC_FN_OLD):
        raise SystemExit("patch_libchiaki.CC_FN_NEW no longer ends with CC_FN_OLD")
    report = pl.CC_FN_NEW[: -len(pl.CC_FN_OLD)]
    sim = (ROOT / "tests" / "loss_replay" / "sim.c").read_text(encoding="utf-8")
    return (
        "#include <stdio.h>\n#include <stdbool.h>\n#include <stdint.h>\n\n"
        "/* ---- engine/psrelay_engine.c ---- */\n" + hold.group(0) + "\n\n" + watch.group(0) + "\n\n"
        "/* ---- scripts/patch_libchiaki.py: CC_FN_NEW ---- */\n" + report + "\n"
        "/* ---- tests/loss_replay/sim.c ---- */\n" + sim
    )


def compiler() -> str | None:
    for cc in (os.environ.get("CC"), "gcc", "cc", "clang"):
        if cc and shutil.which(cc):
            return cc
    return None


def build(out_dir: Path) -> Path:
    cc = compiler()
    if not cc:
        raise SystemExit("no C compiler (gcc, cc or clang) found")
    c = out_dir / "loss_replay.c"
    c.write_text(sim_source(), encoding="utf-8")
    exe = out_dir / ("loss_replay.exe" if os.name == "nt" else "loss_replay")
    subprocess.run([cc, "-O2", "-std=c11", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c), "-lm"], check=True)
    return exe


def run(exe: Path, args: list[str], seed: int) -> dict:
    out = subprocess.run([str(exe), *args, f"seed={seed}"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


STATS_RE = re.compile(r"STATS .*?\bloss=([0-9.]+).*?\brtt_ms=([0-9.]+)")


def trace_from_log(log_text: str, step_s: float = 5.0) -> str:
    """'seconds loss rtt' lines from the engine's STATS lines (one every ~5 s).

    STATS loss is libchiaki's latest 200 ms report, so it's a sample of each
    interval, not its average: a replay is a plausible rerun, not an exact one.
    """
    lines = []
    for i, m in enumerate(STATS_RE.finditer(log_text)):
        lines.append(f"{i * step_s:.1f} {float(m.group(1)):.4f} {float(m.group(2)):.1f}")
    return "\n".join(lines) + ("\n" if lines else "")


def summarise(results: list[dict]) -> dict:
    """Mean over seeds (max for the worst-case columns)."""
    worst = {"recovery_max_ms", "freeze_max_ms", "smear_max_ms", "episodes_open", "report_wait_max_ms", "starve_max_ms", "after_silence_max_ms"}
    out = {}
    for key, _, _ in COLUMNS:
        vals = [r[key] for r in results]
        out[key] = max(vals) if key in worst else statistics.fmean(vals)
    out["min_mbps"] = min(r["min_mbps"] for r in results)
    return out


def table(rows: list[tuple[str, dict]], markdown: bool, columns=None) -> str:
    columns = columns or COLUMNS
    head = ["run"] + [c[1] for c in columns]
    body = [[label] + [fmt.format(s[key]) for key, _, fmt in columns] for label, s in rows]
    if markdown:
        lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        lines += ["| " + " | ".join(r) + " |" for r in body]
        return "\n".join(lines)
    widths = [max(len(x[i]) for x in [head] + body) for i in range(len(head))]
    return "\n".join("  ".join(x[i].rjust(widths[i]) for i in range(len(head))) for x in [head] + body)


NOTES = """\
Means over seeds {seeds} (worst case for "max" and "unhealed" columns). A
simulation, not a PS5: hold_decide and the loss-report filter are PSRelay's
real code; the link, the PS5 encoder and its bitrate control are models
(tests/loss_replay/sim.c). "no-reref" assumes the PS5 ignores corrupt-frame
reports, so only a keyframe heals the picture.
"""


MATRIX_NOTES = """\
Worst seed of {seeds} per column. Random loss is spread evenly ("in pairs":
two packets at a time); jitter delays each frame by up to that much; spikes
lift the round trip to 250-450 ms for 1-4 s every 15-30 s; a cap is a router
queue (60 ms unless stated) that drops what doesn't fit, starting a minute
in. CI fails when a row breaks its limits (scripts/loss_replay.py MATRIX).
"""


CLIMB_NOTES = """\
A minute of 10-20% bursts, then 15 clean minutes (scenario cut_then_clean).
"No climb" is the PS5 as logged on 4 Dec (five clean minutes at 7.5 of 40
Mbps); the refresh is the real TargetRecoveryWatch fed simulated STATS lines,
plus {cost:.0f} s for the fresh session (assumed: home; through PSN it can be a
minute). "Restored" is back to 90% of the asked bitrate.
""".format(cost=REFRESH_COST_S)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--markdown", type=Path, help="write the table as Markdown here")
    ap.add_argument("--json", type=Path, help="write every run's measurements here")
    ap.add_argument("--log", type=Path, help="replay a PSRelay stream log's STATS loss and RTT")
    ap.add_argument("--seeds", type=int, default=len(SEEDS))
    a = ap.parse_args(argv)
    seeds = list(range(1, a.seeds + 1))
    with tempfile.TemporaryDirectory() as tmp:
        exe = build(Path(tmp))
        runs = RUNS
        if a.log:
            trace = Path(tmp) / "trace.txt"
            text = trace_from_log(a.log.read_text(encoding="utf-8", errors="replace"))
            if not text.strip():
                print(f"no STATS lines in {a.log}", file=sys.stderr)
                return 1
            trace.write_text(text, encoding="utf-8")
            runs = [("log", [f"trace={trace}"]), ("log no-reref", [f"trace={trace}", "reref=0"])]
        everything, rows = {}, []
        for label, args in runs:
            res = [run(exe, args, s) for s in seeds]
            everything[label] = res
            rows.append((label, summarise(res)))
        climb_rows, matrix_rows, failures = [], [], []
        if not a.log:
            for label, args, limits in MATRIX:
                res = [run(exe, args, s) for s in seeds]
                everything["matrix: " + label] = res
                matrix_rows.append((label, matrix_worst(res)))
                failures += matrix_failures(label, limits, res)
            for label, args, refresh, quiet_at in CLIMB_RUNS:
                res = [climb_back(exe, args, s, refresh, quiet_at) for s in seeds]
                everything["climb: " + label] = res
                climb_rows.append((label, {k: statistics.fmean(r[k] for r in res) for k, _, _ in CLIMB_COLUMNS}))
    print(table(rows, markdown=False))
    if matrix_rows:
        print()
        print(table(matrix_rows, markdown=False, columns=MATRIX_COLUMNS))
    if climb_rows:
        print()
        print(table(climb_rows, markdown=False, columns=CLIMB_COLUMNS))
    for f in failures:
        print("OVER LIMIT: " + f, file=sys.stderr)
    if a.markdown:
        md = "## Burst-loss replay\n\n" + table(rows, markdown=True) + "\n\n" + NOTES.format(seeds=seeds)
        if matrix_rows:
            md += "\n## Network-impairment matrix\n\n" + table(matrix_rows, markdown=True, columns=MATRIX_COLUMNS) + "\n\n" + MATRIX_NOTES.format(seeds=seeds)
            if failures:
                md += "\n**Over limit:**\n\n" + "\n".join("- " + f for f in failures) + "\n"
        if climb_rows:
            md += "\n## Climb-back after a loss episode\n\n" + table(climb_rows, markdown=True, columns=CLIMB_COLUMNS) + "\n\n" + CLIMB_NOTES
        a.markdown.write_text(md, encoding="utf-8")
    if a.json:
        a.json.write_text(json.dumps(everything, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
