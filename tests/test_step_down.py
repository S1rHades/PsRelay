"""The engine's slow-draw step-down (v2.17, ponytail audit 3 and 4), compiled
on its own from the STEP_DOWN markers in engine/psrelay_engine.c: about 3 s
of slow frames in a row takes one step, a fast frame starts the count again,
frame generation goes first, and FSR steps straight to off."""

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
    step = step_down(measured, level, fg, draw, 1000.0 / 60, 60, slow);
  return step;
}

int main(void)
{
  int slow = 0;
  const double fast = 5.0, too_slow = 15.0; /* a 60 fps frame is 16.7 ms; slow is > 13.3 */
  /* 3 s of slow frames (180) is not yet a step; the 181st is */
  if(run(true, 3, false, too_slow, 180, &slow) != STEP_NONE) { puts("stepped before 3 s"); return 1; }
  if(step_down(true, 3, false, too_slow, 1000.0 / 60, 60, &slow) != STEP_UPSCALE_DOWN) { puts("no step after 3 s"); return 1; }
  if(slow != 0) { puts("count not reset after a step"); return 1; }
  /* one fast frame starts the count again */
  slow = 0;
  run(true, 3, false, too_slow, 150, &slow);
  step_down(true, 3, false, fast, 1000.0 / 60, 60, &slow);
  if(slow != 0) { puts("fast frame kept the count"); return 1; }
  if(run(true, 3, false, too_slow, 150, &slow) != STEP_NONE) { puts("slow frames added up across a fast one"); return 1; }
  /* frame generation goes first */
  slow = 0;
  if(run(true, 3, true, too_slow, 1000, &slow) != STEP_FRAME_GEN_OFF) { puts("frame gen not first"); return 1; }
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
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-o", str(exe), str(c)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_render_thread_uses_the_rule():
    assert "int step = step_down(!cfg.test_file && !nav_mode && last_gpu_ms >= 0," in SRC
    assert "set_upscale(lower_upscale(upscale_level));" in SRC
    assert "upscale_level == 3 ? 1" not in SRC
