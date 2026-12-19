"""Latency instrumentation (v1.71): engine/latency.h compiled on its own, the
libchiaki first-packet stamp, the LATENCY/LATTEST lines in the stream summary,
the latency test setting, and scripts/latency_report.py."""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
#include "latency.h"
static int fail(const char *what) { printf("WRONG: %s\n", what); return 1; }
static LatTimes mk(double first, double net, double queue, double dec, double wait, double pace, double draw, double swap)
{
  LatTimes t = {0};
  t.first = first; t.complete = first + net; t.dec_start = t.complete + queue; t.decoded = t.dec_start + dec;
  t.taken = t.decoded + wait; t.present = t.taken + pace; t.submitted = t.present + draw; t.presented = t.submitted + swap;
  return t;
}
int main(void)
{
  float st[LAT_STAGES];
  LatTimes t = mk(1000, 4, 0.5, 2, 0.25, 1, 1.5, 12);
  if(!lat_stages(&t, st)) return fail("good frame accepted");
  if(st[LAT_NET] != 4.0f || st[LAT_SWAP] != 12.0f || st[LAT_TOTAL] != 21.25f) return fail("stages are the differences");
  LatTimes bad = t; bad.dec_start = 0;
  if(lat_stages(&bad, st)) return fail("a missing stamp is refused");
  bad = t; bad.taken = bad.decoded - 50;
  if(lat_stages(&bad, st)) return fail("time running backwards is refused");

  /* 100 frames, total 10..109 ms (net carries the spread). */
  static LatWindow w;
  for(int i = 0; i < 100; i++) { LatTimes f = mk(1000 + i * 16.7, 1 + i, 0, 1, 0, 0, 1, 7); lat_add(&w, &f); }
  lat_add(&w, &bad);
  char buf[640]; float p50 = 0;
  if(lat_format(&w, buf, sizeof buf, &p50) <= 0) return fail("formatted");
  printf("%s\n", buf);
  if(!strstr(buf, "n=100 skipped=1 total=59.0/104.0/109.0")) return fail("total median/p95/worst");
  if(!strstr(buf, " net=50.0/95.0/100.0")) return fail("net stage");
  if(p50 != 59.0f) return fail("total median handed back");
  if(w.n != 0 || w.skipped != 0) return fail("window starts again");
  if(lat_format(&w, buf, sizeof buf, NULL) != 0) return fail("an empty window says nothing");
  /* More frames than the window holds: kept to the first LAT_WINDOW. */
  for(int i = 0; i < LAT_WINDOW + 50; i++) { LatTimes f = mk(1000, 1, 0, 1, 0, 0, 1, 7); lat_add(&w, &f); }
  if(w.n != LAT_WINDOW) return fail("window capped");

  /* Probe: a still screen sends ~800-byte frames. */
  LatProbe p = {0};
  double now = 0;
  lat_probe_press(&p, 5);
  if(p.press) return fail("no press timed before there's a baseline");
  for(int i = 0; i < 20; i++, now += 16.7) lat_probe_frame(&p, now, 700 + (i % 5) * 50, false, false, now + 5);
  lat_probe_press(&p, now);
  if(p.press != now) return fail("press timed on a still screen");
  double press = now;
  /* Small frames, then a keyframe and a damaged big frame: none is the answer. */
  for(int i = 0; i < 3; i++) { now += 16.7; if(lat_probe_frame(&p, now, 900, false, false, now + 5)) return fail("small frame isn't the answer"); }
  now += 16.7; if(lat_probe_frame(&p, now, 90000, true, false, now + 5)) return fail("keyframe isn't the answer");
  now += 16.7; if(lat_probe_frame(&p, now, 90000, false, true, now + 5)) return fail("damaged frame isn't the answer");
  /* The menu moves: a frame several times the baseline. */
  now += 16.7;
  double got = lat_probe_frame(&p, now, 12000, false, false, now + 5);
  if(got != press || p.press != 0 || p.found != 1) return fail("the bigger frame answers the press");
  /* A frame whose first packet came before the press can't answer it. */
  LatProbe q = p;
  q.nsizes = 0; q.next = 0;
  for(int i = 0; i < 20; i++, now += 16.7) lat_probe_frame(&q, now, 800, false, false, now + 5);
  lat_probe_press(&q, now + 10);
  if(lat_probe_frame(&q, now, 20000, false, false, now + 15)) return fail("a frame from before the press");
  /* No reaction within the timeout: given up, counted. */
  double t2 = now + 10;
  if(lat_probe_frame(&q, t2 + 20, 800, false, false, t2 + LAT_PROBE_TIMEOUT_MS + 1) || q.press || q.timeouts != 1) return fail("timeout");
  /* A busy scene (big frames all the time): not timed. */
  LatProbe b = {0};
  for(int i = 0; i < 20; i++) lat_probe_frame(&b, i * 16.7, 60000, false, false, i * 16.7);
  lat_probe_press(&b, 400);
  if(b.press || b.busy != 1) return fail("busy scene not timed");
  printf("OK\n");
  return 0;
}
"""


def test_latency_header_stages_percentiles_and_probe(tmp_path):
    if shutil.which("gcc") is None:
        pytest.skip("no gcc")
    c = tmp_path / "lat.c"
    c.write_text(HARNESS, encoding="utf-8")
    exe = tmp_path / "lat"
    subprocess.run(["gcc", "-std=c11", "-O1", "-Wall", "-Werror", "-Wno-unused-function", f"-I{ROOT / 'engine'}",
                    str(c), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_engine_uses_the_header_and_reports_latency():
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert '#include "latency.h"' in src
    assert 'say("LATENCY %s"' in src and 'say("LATTEST ' in src
    # The 5 s line comes with every STATS line, and at the end of a self-test
    # (the usual one and the frozen-picture Control Center one, v2.22).
    assert src.count("lat_say(&latw);") == 3
    # The CSV is only written in latency test mode.
    assert "if(!cfg.latency_test || !cfg.latency_csv[0])" in src


def _patcher():
    spec = importlib.util.spec_from_file_location("plc_latency", ROOT / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, ["x"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    return m


def _src():
    for c in (os.environ.get("CHIAKI_SRC"), ROOT / "build" / "chiaki-ng-src"):
        if c and (Path(c) / "lib" / "src" / "videoreceiver.c").exists():
            return Path(c)
    return None


def test_first_packet_stamp_applies_after_the_video_patches(tmp_path):
    src = _src()
    if src is None:
        pytest.skip("no chiaki-ng source")
    shutil.copytree(src / "lib", tmp_path / "lib")
    m = _patcher()
    for name in ("patch_lost", "patch_video", "patch_latency"):
        getattr(m, name)(tmp_path)
    v = (tmp_path / "lib" / "src" / "videoreceiver.c").read_text(encoding="utf-8")
    assert "volatile uint64_t psrelay_frame_first_us;" in v
    # Stamped when a new frame starts, before its buffers are set up.
    i = v.index("psrelay_frame_first_us = chiaki_time_now_monotonic_us();")
    assert i < v.index("err = chiaki_frame_processor_alloc_frame", i)
    # ...and after the previous frame was flushed (its stamp was read by then).
    assert v.rindex("err = chiaki_video_receiver_flush_frame(video_receiver);", 0, i) < i
    m.patch_latency(tmp_path)  # a second run changes nothing
    assert (tmp_path / "lib" / "src" / "videoreceiver.c").read_text(encoding="utf-8") == v
    if shutil.which("gcc"):
        subprocess.run(["gcc", "-fsyntax-only", "-w", f"-I{tmp_path}/lib/include",
                        str(tmp_path / "lib" / "src" / "videoreceiver.c")], check=True)


def test_latency_lines_reach_the_stream_summary():
    from psrelay.core.report import StreamReport, parse_latency

    assert parse_latency("LATENCY n=0") is None
    r = StreamReport("PS5")
    r.feed_line("READY decode=hw")
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    for total in (20.0, 22.0, 30.0):
        r.feed_line(f"LATENCY n=300 skipped=0 total={total}/{total + 8}/{total + 20} net=3.0/9.0/15.0 queue=0.1/0.3/1.0 "
                    "decode=2.0/2.5/4.0 wait=0.2/1.0/2.0 pace=0.0/4.0/8.0 draw=1.0/1.5/3.0 swap=12.0/16.0/18.0")
    r.feed_line("LATTEST press_to_frame_ms=95.0 press_to_screen_ms=120.0 pc_ms=25.0 bytes=12000")
    r.feed_line("LATTEST press_to_frame_ms=105.0 press_to_screen_ms=131.0 pc_ms=26.0 bytes=11000")
    r.feed_line("LATTEST press_to_frame_ms=99.0 press_to_screen_ms=124.0 pc_ms=25.0 bytes=13000")
    lat = r.summary()["latency"]
    assert lat["frames"] == 900
    assert (lat["total_p50_ms"], lat["total_p95_ms"], lat["total_worst_ms"]) == (22.0, 30.0, 50.0)
    assert lat["stages_p50_ms"]["swap"] == 12.0 and lat["stages_p95_ms"]["net"] == 9.0
    t = lat["test"]
    assert t == {"presses": 3, "press_to_screen_ms": 124.0, "press_to_screen_min_ms": 120.0,
                 "press_to_screen_max_ms": 131.0, "press_to_frame_ms": 99.0, "pc_ms": 25.0}
    # A stream without the lines (older engine) has no latency block.
    assert StreamReport("PS5").summary()["latency"] is None


def test_latency_lines_are_always_logged():
    from psrelay.core.runner import _SharedLog

    assert any("LATENCY n=1".startswith(p) for p in _SharedLog.ALWAYS)
    assert any("LATTEST press_to_frame_ms=1".startswith(p) for p in _SharedLog.ALWAYS)


def test_latency_test_setting_is_off_by_default_and_reaches_the_engine():
    from psrelay.core.config import StreamSettings
    from psrelay.core.engine import _stream_lines

    assert StreamSettings().normalised().latency_test is False
    assert _stream_lines(StreamSettings())["latency_test"] == 0
    assert _stream_lines(StreamSettings(latency_test=True))["latency_test"] == 1
    assert StreamSettings(latency_test="yes").normalised().latency_test is False  # only a real true
    app = (ROOT / "psrelay" / "ui" / "web" / "app.js").read_text(encoding="utf-8")
    assert 'key: "latency_test", label: "Latency test"' in app


def test_latency_csv_files_are_pruned_with_the_logs(tmp_path):
    from psrelay.core.applog import prune

    old = tmp_path / "latency-20200101-120000.csv"
    old.write_text("kind\n")
    os.utime(old, (0, 0))
    assert old in prune(tmp_path, today="20261206")


def test_latency_report_script(tmp_path, capsys):
    spec = importlib.util.spec_from_file_location("latency_report", ROOT / "scripts" / "latency_report.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    rows = ["kind,t_s,net,queue,decode,wait,pace,draw,swap,total,bytes,press_to_frame,press_to_screen"]
    for i in range(120):
        total = 20 + (i % 10)
        rows.append(f"frame,{i / 60:.4f},3.00,0.10,2.00,0.20,0.00,1.00,{total - 6.3:.2f},{total:.2f},900,,")
    rows.append("press,1.0000,,,,,,,,,,,")
    rows.append("frame,1.1000,3.00,0.10,2.00,0.20,0.00,1.00,15.00,21.30,12000,98.0,121.0")
    rows.append("superseded,1.1100,3.00,0.10,2.00,0.00,0.00,0.00,0.00,0.00,800,,")
    rows.append("# 3 rows not written (the writer fell behind)")
    f = tmp_path / "latency-x.csv"
    f.write_text("\n".join(rows) + "\n")
    assert m.main([str(f)]) == 0
    out = capsys.readouterr().out
    assert "121 frames shown" in out
    assert "1 decoded frames were replaced" in out
    assert re.search(r"^total\s+24\.0\s+29\.0", out, re.M)
    assert "1 of 1 presses timed" in out and "median 121 ms" in out
