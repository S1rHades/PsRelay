"""The engine's slow-draw step-down (v2.17, ponytail audit 3 and 4), compiled
on its own from the STEP_DOWN markers in engine/psrelay_engine.c: about 3 s
of slow frames in a row takes one step, a fast frame starts the count again,
frame generation goes before the upscaling, and FSR steps straight to off.
v2.55: the colour's enlarging goes before both, and sooner, also when the chip
is only much slower than it was (26 Dec: 8 -> 20 ms at 30 fps)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")

MAIN = r"""
static int run(bool measured, int level, bool fg, double draw, int frames, int *slow)
{
  int step = STEP_NONE;
  for(int i = 0; i < frames && step == STEP_NONE; i++)
    step = step_down(measured, level, false, fg, false, draw, 1000.0 / 60, 60, slow);
  return step;
}

int main(void)
{
  int slow = 0;
  const double fast = 5.0, too_slow = 15.0; /* a 60 fps frame is 16.7 ms; slow is > 13.3 */
  /* 3 s of slow frames (180) is not yet a step; the 181st is */
  if(run(true, 3, false, too_slow, 180, &slow) != STEP_NONE) { puts("stepped before 3 s"); return 1; }
  if(step_down(true, 3, false, false, false, too_slow, 1000.0 / 60, 60, &slow) != STEP_UPSCALE_DOWN) { puts("no step after 3 s"); return 1; }
  if(slow != 0) { puts("count not reset after a step"); return 1; }
  /* one fast frame starts the count again */
  slow = 0;
  run(true, 3, false, too_slow, 150, &slow);
  step_down(true, 3, false, false, false, fast, 1000.0 / 60, 60, &slow);
  if(slow != 0) { puts("fast frame kept the count"); return 1; }
  if(run(true, 3, false, too_slow, 150, &slow) != STEP_NONE) { puts("slow frames added up across a fast one"); return 1; }
  /* frame generation goes before the upscaling */
  slow = 0;
  if(run(true, 3, true, too_slow, 1000, &slow) != STEP_FRAME_GEN_OFF) { puts("frame gen not before upscaling"); return 1; }
  /* not measured (Control Center open, test file, no GPU timings): never */
  slow = 0;
  if(run(false, 3, true, too_slow, 1000, &slow) != STEP_NONE) { puts("stepped without GPU timings"); return 1; }
  /* nothing left to lower */
  slow = 0;
  if(run(true, 0, false, too_slow, 1000, &slow) != STEP_NONE) { puts("stepped below off"); return 1; }
  /* FSR goes straight to off; enhanced -> sharp -> off */
  if(lower_upscale(3) != 0 || lower_upscale(2) != 1 || lower_upscale(1) != 0 || lower_upscale(0) != 0) { puts("wrong levels"); return 1; }
  puts("OK");
  return 0;
}
"""


def test_step_down_rule(tmp_path):
    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    part = re.search(r"// STEP_DOWN_BEGIN.*?// STEP_DOWN_END", SRC, re.S).group(0)
    c = tmp_path / "t.c"
    c.write_text("#include <stdio.h>\n#include <stdbool.h>\n" + part + "\n" + MAIN, encoding="utf-8")
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_render_thread_uses_the_rule():
    assert "bool measured = !cfg.test_file && !nav_mode && last_gpu_ms >= 0;" in SRC
    assert "set_upscale(lower_upscale(upscale_level));" in SRC
    assert "upscale_level == 3 ? 1" not in SRC


def _run(tmp_path, main):
    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    parts = [re.search(rf"// {b}_BEGIN.*?// {b}_END", SRC, re.S).group(0) for b in ("STEP_DOWN", "STEP_UP")]
    c = tmp_path / "s.c"
    c.write_text("#include <stdio.h>\n#include <stdbool.h>\n#include <assert.h>\n" + "\n".join(parts)
                 + "\nint main(void)\n{\n" + main + "\nreturn 0;\n}\n", encoding="utf-8")
    subprocess.run(["gcc", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(tmp_path / "s"), str(c)], check=True)
    r = subprocess.run([str(tmp_path / "s")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_the_normal_cost_is_the_fastest_five_seconds(tmp_path):
    _run(tmp_path, """
    DrawNormal n = {0};
    for(int i = 0; i < 149; i++)
        assert(!draw_normal(&n, 8, 30) && n.ms == 0);  /* not known yet */
    assert(draw_normal(&n, 8, 30) && n.ms == 8);
    for(int i = 0; i < 30 * 600; i++)
        assert(!draw_normal(&n, 20, 30));              /* a slow chip never becomes the normal */
    assert(n.ms == 8);
    n = (DrawNormal){0};
    for(int i = 0; i < 150; i++) draw_normal(&n, 20, 30);
    int lower = 0;
    for(int i = 0; i < 150; i++) lower += draw_normal(&n, 8, 30);
    assert(lower == 1 && n.ms == 8);                   /* started slow: the faster cost replaces it */
    """)


def test_a_chip_is_slow_against_its_own_normal(tmp_path):
    _run(tmp_path, """
    const double f30 = 1000.0 / 30, f60 = 1000.0 / 60;
    assert(chip_slowed(7.9, 20.4, f30) && chip_slowed(7.9, 20.4, f60)); /* 26 Dec */
    assert(!chip_slowed(7.9, 9.3, f30) && !chip_slowed(7.9, 9.3, f60)); /* every other stream */
    assert(!chip_slowed(0, 20.4, f30));                                 /* normal not known */
    assert(!chip_slowed(1, 4, f60));                                    /* a fast chip saving power has time to spare */
    """)


def test_the_colour_goes_first_and_after_two_seconds(tmp_path):
    _run(tmp_path, """
    const double f30 = 1000.0 / 30, f60 = 1000.0 / 60;
    int slow = 0, i;
    for(i = 0; step_down(true, 3, true, false, true, 20.4, f30, 30, &slow) == STEP_NONE; i++) assert(i < 1000);
    assert(i == 60);
    /* light already: 20 ms at 30 fps costs no more of the picture */
    slow = 0;
    for(i = 0; i < 30000; i++) assert(step_down(true, 3, false, false, true, 20.4, f30, 30, &slow) == STEP_NONE);
    /* at normal speed nothing is touched */
    for(i = 0; i < 60000; i++) assert(step_down(true, 3, true, false, false, 9.3, f60, 60, &slow) == STEP_NONE);
    /* too slow for the frame rate: colour, then frame generation, then upscaling */
    int step;
    slow = 0;
    while(!(step = step_down(true, 3, true, true, false, 15, f60, 60, &slow))) ;
    assert(step == STEP_COLOUR_LIGHT && slow == 0);
    while(!(step = step_down(true, 3, false, true, false, 15, f60, 60, &slow))) ;
    assert(step == STEP_FRAME_GEN_OFF);
    while(!(step = step_down(true, 3, false, false, false, 15, f60, 60, &slow))) ;
    assert(step == STEP_UPSCALE_DOWN);
    /* never without timings */
    for(i = 0; i < 1000; i++) assert(step_down(false, 3, true, true, true, 20.4, f30, 30, &slow) == STEP_NONE);
    """)


def test_the_full_colour_returns_even_when_the_chip_recovered_at_once(tmp_path):
    _run(tmp_path, """
    StepUp s = {0};
    int n = 0;
    /* fast again within the first second, so there's no slow cost to compare with */
    while(!step_up(&s, 5, 7.9, 30)) assert(++n < 30 * 63);
    s = (StepUp){0};
    for(int i = 0; i < 30 * 600; i++)
        assert(!step_up(&s, 12, 7.9, 30)); /* still slow */
    """)


def test_the_engine_lightens_only_the_colour_and_learns_only_from_the_full_picture():
    body = SRC[SRC.index("static void set_upscale(int level)\n{"):]
    assert "colour_light ? &pl_filter_bilinear : &pl_filter_spline36" in body[:body.index("\n}\n")]
    assert "colour_light || upscale_level != cfg.upscale" in SRC
    assert "upscale_level < cfg.upscale ? step_ups < 2 : colour_light" in SRC


def test_a_reconnect_keeps_the_normal_cost():
    """A reconnect starts a new engine: on a chip that's slow by then, it would take slow for normal."""
    from types import SimpleNamespace

    from psrelay.core.runner import StreamSession

    s = SimpleNamespace(_link_skipped=False, _draw_normal="")
    StreamSession._on_link_line(s, "DRAWNORMAL 7.90 1920x1080:1920x1200:3:16:0")
    assert s._draw_normal == "7.90 1920x1080:1920x1200:3:16:0"
    assert 'say("DRAWNORMAL %s", normal_kept);' in SRC and '!strcmp(k, "draw_normal")' in SRC
