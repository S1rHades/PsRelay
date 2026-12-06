"""Summarise a latency test CSV written by PSRelay's engine (v1.71).

With Settings > Streaming > More streaming options > Latency test on, each
stream writes logs/latency-YYYYMMDD-HHMMSS.csv next to the engine log
(%LOCALAPPDATA%/PSRelay/logs on Windows). This prints, per stage, the median,
95th percentile and worst frame, and the button-to-picture results:

    python scripts/latency_report.py <latency-....csv> [--skip-s 10]

Stages (ms, see engine/latency.h): net = first packet to frame assembled,
queue = waiting for the decoder, decode, wait = decoded to picked up for
drawing, pace = frame pacing wait, draw = drawing, swap = handing it to the
display, total = first packet to handed to the display.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

STAGES = ("net", "queue", "decode", "wait", "pace", "draw", "swap", "total")


def pct(vals: list[float], p: float) -> float:
    """Nearest-rank percentile (the engine's own definition)."""
    if not vals:
        return 0.0
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(p * len(s) + 0.999999) - 1))
    return s[k]


def read(path: Path, skip_s: float = 0.0) -> dict:
    frames: list[dict] = []
    superseded = presses = 0
    tests: list[tuple[float, float]] = []
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        for r in rows:
            try:
                t = float(r["t_s"])
            except (TypeError, ValueError):
                continue
            if t < skip_s:
                continue
            kind = r.get("kind")
            if kind == "press":
                presses += 1
            elif kind == "superseded":
                superseded += 1
            elif kind == "frame":
                try:
                    st = {s: float(r[s]) for s in STAGES}
                except (TypeError, ValueError):
                    continue
                if st["total"] <= 0:
                    continue  # timestamps that didn't make sense (written as zeros)
                st["t"] = t
                st["bytes"] = int(r.get("bytes") or 0)
                frames.append(st)
                if r.get("press_to_screen"):
                    tests.append((float(r["press_to_frame"]), float(r["press_to_screen"])))
    return {"frames": frames, "superseded": superseded, "presses": presses, "tests": tests}


def summarise(data: dict) -> str:
    frames, tests = data["frames"], data["tests"]
    out = []
    if frames:
        secs = frames[-1]["t"] - frames[0]["t"]
        out.append(f"{len(frames)} frames shown over {secs:.0f} s"
                   f" ({len(frames) / secs:.1f} fps)" if secs > 0 else f"{len(frames)} frames shown")
        if data["superseded"]:
            out.append(f"{data['superseded']} decoded frames were replaced by a newer one before they were shown")
        out.append("")
        out.append(f"{'stage':<8}{'median':>9}{'p95':>9}{'p99':>9}{'worst':>9}   (ms)")
        for s in STAGES:
            v = [f[s] for f in frames]
            out.append(f"{s:<8}{pct(v, 0.5):>9.1f}{pct(v, 0.95):>9.1f}{pct(v, 0.99):>9.1f}{max(v):>9.1f}")
        out.append("total = first packet of a frame -> handed to the display. Add the display's own")
        out.append("delay (half a refresh on average, plus the screen's processing) for photons.")
    else:
        out.append("No shown frames in this file.")
    out.append("")
    if tests:
        scr = [b for _, b in tests]
        frm = [a for a, _ in tests]
        out.append(f"Button-to-picture: {len(tests)} of {data['presses']} presses timed")
        out.append(f"  press -> picture handed to the display: median {pct(scr, 0.5):.0f} ms"
                   f" (min {min(scr):.0f}, max {max(scr):.0f})")
        out.append(f"  of which PS5 + network (press -> first packet of the answer): median {pct(frm, 0.5):.0f} ms")
    elif data["presses"]:
        out.append(f"{data['presses']} presses, none timed: press left/right on the PS5 home screen or a"
                   " settings list (a still screen, where the answer is a clearly bigger frame).")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--skip-s", type=float, default=0.0, help="ignore the first seconds (connection settling)")
    a = ap.parse_args(argv)
    if not a.csv.exists():
        print(f"no such file: {a.csv}", file=sys.stderr)
        return 2
    print(summarise(read(a.csv, a.skip_s)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
