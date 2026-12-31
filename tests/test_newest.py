"""Newest picture first (v2.56): the setting, the engine's stdin, and the pure C
rules in engine/newest.h compiled on their own (the engine is Windows-only; it
runs with --newest on lavapipe in the engine CI)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from psrelay.core import engine
from psrelay.core.config import Console, StreamSettings
from psrelay.core.runner import study_settings

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
HOST = {"nickname": "PS5-1", "regist_key": bytes(16), "rp_key": bytes(range(16)), "target": 1000100}


def lines(s: StreamSettings) -> dict:
    text = engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s)
    return dict(l.split("=", 1) for l in text.splitlines()[:-1])


def test_off_by_default_and_sent_to_the_engine():
    assert lines(StreamSettings())["newest"] == "0"
    assert lines(StreamSettings(newest=True))["newest"] == "1"


def test_unknown_values_mean_off():
    for v in ("on", None, 1, ""):
        assert StreamSettings(newest=v).normalised().newest is False


def test_in_the_stream_summary():
    assert study_settings(StreamSettings(newest=True).normalised())["newest"] is True


def test_settings_row_under_more_connection_settings():
    js = (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8")
    row = next(l for l in js.splitlines() if 'key: "newest"' in l)
    assert 'adv: "netadv"' in row and "pc: true" in row
    assert '[false, "Off"], [true, "On"]' in row
    assert "skip" in row  # the cost is said where the choice is made


HARNESS = r"""
#include <stdio.h>
#include "newest.h"

#define T (1000.0 / 60)

/* Pictures every `per` ms, on screen `after` ms later; every `every`th is
   ready `late` ms later than that. Returns the picture it gave up at, or 0. */
static int play(double per, double after, int every, double late, double net_late, double vblank, double refresh, int n, int *uneven)
{
  NewestWatch w = {0};
  *uneven = 0;
  for(int i = 1; i <= n; i++)
  {
    double odd = every && i % every == 0;
    double arrived = i * per + odd * net_late;
    bool off = newest_uneven_too_often(&w, arrived + after + odd * late, arrived, vblank, refresh);
    *uneven += w.last_uneven;
    if(off)
      return i;
  }
  return 0;
}

#define CHECK(c) do { if(!(c)) { printf("line %d: %s\n", __LINE__, #c); return 1; } } while(0)

int main(void)
{
  int u;
  /* one picture per refresh, ready mid-refresh: never uneven */
  CHECK(play(T, 8, 0, 0, 0, 0, T, 6000, &u) == 0 && u == 0);
  /* one in four is ready after the refresh it was meant for: one refresh
     repeats, the next shows two pictures' worth. Off after 10 s, not sooner. */
  CHECK(play(T, 8, 4, 12, 0, 0, T, 6000, &u) == NEWEST_WINDOW + 1);
  /* one in fifty: a rare skip isn't a reason to turn it off */
  CHECK(play(T, 8, 50, 12, 0, 0, T, 6000, &u) == 0 && u > 0);
  /* the same lateness, but the network's: not this setting's fault */
  CHECK(play(T, 8, 20, 0, 12, 0, T, 6000, &u) == 0);
  /* 30 fps on 60 Hz, and 60 fps on 144 Hz (2 or 3 refreshes each) are even */
  CHECK(play(2 * T, 8, 0, 0, 0, 0, T, 3000, &u) == 0 && u == 0);
  CHECK(play(T, 8, 0, 0, 0, 0, 1000.0 / 144, 6000, &u) == 0 && u == 0);
  /* no refresh clock: nothing is judged */
  CHECK(play(T, 8, 4, 12, 0, 0, 0, 6000, &u) == 0 && u == 0);
  /* the refresh clock may be read long before or after the picture */
  CHECK(play(T, 8, 0, 0, 0, 5e6, T, 6000, &u) == 0 && u == 0);
  /* a pause (menu, minimised) starts again rather than counting as a skip */
  NewestWatch w = {0};
  newest_uneven_too_often(&w, 10, 2, 0, T);
  newest_pause(&w);
  newest_uneven_too_often(&w, 10 + 40 * T, 2 + T, 0, T);
  CHECK(!w.last_uneven);
  puts("OK");
  return 0;
}
"""


def test_rules(tmp_path):
    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    c = tmp_path / "t.c"
    c.write_text(HARNESS, encoding="utf-8")
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-I", str(ROOT / "engine"), "-o", str(exe), str(c), "-lm"], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_nothing_changes_in_the_engine_while_it_is_off():
    pick = SRC[SRC.index("static VkPresentModeKHR pick_present_mode(void)"):SRC.index("static const char *present_mode_name")]
    assert "if(latest && newest_wanted())" in pick
    assert ".features = cfg.newest ? &latest_features : NULL," in SRC  # the driver isn't asked for anything new
    assert ".swapchain_depth = present_mode_used == VK_PRESENT_MODE_FIFO_LATEST_READY_KHR ? 2 : 1," in SRC


def test_the_engine_goes_back_when_motion_is_uneven():
    off = SRC[SRC.index("if(newest_uneven_too_often("):]
    off = off[:off.index("NOTICE") + 200]
    assert "newest_off = true;" in off and "create_swapchain()" in off
    assert re.search(r"static bool newest_wanted\(void\)\s*\{\s*return cfg\.newest && !newest_off;", SRC)
