"""Logs (v1.69): kept 14 days and 200 MB in all, today's never deleted; the
engine log collapses bursts of same-shaped lines and caps itself per day."""

import os
import time

from psrelay.core.applog import prune
from psrelay.core.runner import _SharedLog


def _make(logs, name, mb, days_old):
    p = logs / name
    p.write_bytes(b"x" * int(mb * 1024 * 1024))
    t = time.time() - days_old * 86400
    os.utime(p, (t, t))
    return p


def test_old_logs_and_the_oldest_over_the_cap_go_todays_stay(tmp_path):
    today = "20261205"
    old = _make(tmp_path, "engine-20261101.log", 0.1, 34)
    a = _make(tmp_path, "chiaki-20261201.log", 3, 4)
    b = _make(tmp_path, "engine-20261203.log", 3, 2)
    big_today = _make(tmp_path, f"engine-{today}.log", 6, 0)
    own = _make(tmp_path, "psrelay-20261204.log", 0.5, 1)
    other = _make(tmp_path, "sessions.jsonl", 1, 40)  # not a log: never touched here
    gone = prune(tmp_path, max_total_mb=10, today=today)
    assert old in gone and a in gone  # 34 days old; then the oldest until it fits
    assert b.exists() and big_today.exists() and own.exists() and other.exists()


def test_bursts_are_collapsed_with_their_count(tmp_path):
    now = [100.0]
    log = _SharedLog(tmp_path / "e.log", clock=lambda: now[0])
    for i in range(40):
        log.write(f"[chiaki +{i}.5] StreamConnection reporting corrupt frame(s) from {i} to {i + 1}\n")
        log.write(f"STATS fps=0 lost={i}\n" if i % 10 == 0 else "")
    now[0] += 3
    log.write("[psrelay] no new picture for 6 s: reconnecting\n")
    log.f.flush()
    text = (tmp_path / "e.log").read_text()
    assert text.count("reporting corrupt") == 5 + 1  # 5 written, then one summary line
    assert "... 35 more like: [chiaki +39.5]" in text
    assert text.count("STATS ") == 4 and "[psrelay] no new picture" in text


def test_a_day_past_the_cap_keeps_only_psrelays_own_lines(tmp_path):
    log = _SharedLog(tmp_path / "e.log")
    log.size = _SharedLog.MAX_BYTES
    log.write("[chiaki +1.0] Missing reference\n")
    log.write("QUIT 2 The picture froze\n")
    for i in range(20):  # v2.32: a crash's whole stack, though its lines look alike
        log.write(f"CRASH #{i} psrelay-engine.exe+0x{i}\n")
    log.f.flush()
    text = (tmp_path / "e.log").read_text()
    assert "Missing reference" not in text and "QUIT 2" in text and "reached 64 MB" in text and text.count("CRASH #") == 20
