"""v1.62: FSR's upscaling half (EASU) runs only when the picture is really
drawn larger than it arrives (at 1:1 it only blurs), and Stretch (16:9 drawn
11% taller on a 16:10 screen) can use a separable filter instead, measured
in CI by scripts/engine_upscale_preview.py --stretch."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")


def _fn(name):
    i = re.search(rf"static bool {name}\([^;{{]*\)\n\{{", ENGINE).start()
    return ENGINE[i:ENGINE.index("\n}\n", i) + 3]


MAIN = r"""
#include <stdio.h>
#include <stdbool.h>
@FN@
int main(void)
{
  int ok = 1;
  ok &= !fsr_enlarges(1920, 1080, 1920, 1080);   /* 1080p on 1920x1200, Fit: 1:1 */
  ok &=  fsr_enlarges(1920, 1080, 2560, 1440);   /* 1080p on a 2K screen */
  ok &=  fsr_enlarges(1920, 1080, 3840, 2160);   /* 4K */
  ok &=  fsr_enlarges(1920, 1080, 1920, 1200);   /* Stretch on 16:10: taller */
  ok &= !fsr_enlarges(1920, 1080, 1280, 720);    /* a smaller window: shrunk, not enlarged */
  ok &=  fsr_enlarges(1280, 720, 1920, 1080);    /* a 720p stream */
  ok &= !fsr_enlarges(0, 0, 1920, 1080);         /* nothing yet */
  printf("%s\n", ok ? "OK" : "WRONG");
  return ok ? 0 : 1;
}
"""


def test_easu_only_when_the_picture_is_enlarged(tmp_path):
    if shutil.which("gcc") is None:
        pytest.skip("no gcc")
    c = tmp_path / "fsr.c"
    c.write_text(MAIN.replace("@FN@", _fn("fsr_enlarges")), encoding="utf-8")
    exe = tmp_path / "fsr"
    subprocess.run(["gcc", "-O1", "-w", str(c), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_render_picture_drops_easu_at_one_to_one_and_keeps_rcas():
    body = _fn("render_picture")
    assert "fsr_enlarges(src_w, src_h, dst_w, dst_h)" in body
    # RCAS only: the second FSR hook (EASU is first, RCAS second when both are set up).
    assert "p.hooks = &fsr_hooks[1]" in body and "p.num_hooks = 1" in body
    assert "render_params.num_hooks == 2 && render_params.hooks == fsr_hooks" in body
    setup = ENGINE[ENGINE.index("static void set_upscale(int level)"):]
    assert setup.index("fsr_hooks[nh++] = easu_hook") < setup.index("fsr_hooks[nh++] = rcas_hook")
    # Logged once per size, so the logs show what was drawn.
    assert re.search(r'"\[psrelay\] picture %dx%d drawn at %dx%d: FSR upscaling \(EASU\) %s', body)


def test_stretch_can_use_a_separable_filter_and_ci_measures_it():
    body = _fn("render_picture")
    assert "if(cfg.stretch && cfg.stretch_scaler > 0)" in body
    assert "&pl_filter_lanczos" in body and "&pl_filter_spline36" in body
    assert '"--stretch-scaler"' in ENGINE and '"--test-dump-size"' in ENGINE
    action = (ROOT / ".github" / "actions" / "build-engine" / "action.yml").read_text(encoding="utf-8")
    assert "engine_upscale_preview.py ./dist/engine/psrelay-engine.exe chroma.h265 --stretch" in action


def test_stretch_uses_lanczos_by_default():
    assert ".stretch_scaler = 1," in ENGINE


FIT_MAIN = r"""
#include <stdio.h>
#include <stdbool.h>
#define FIT_ONE_TO_ONE_BELOW 1.25
@FN@
int main(void)
{
  int ok = 1;
  ok &=  fit_one_to_one(1920, 1080, 1920, 1200);  /* 16:10 laptop: 1:1 with bars (7 Dec) */
  ok &=  fit_one_to_one(1920, 1080, 2048, 1152);  /* 1.07x */
  ok &=  fit_one_to_one(1920, 1080, 2112, 1188);  /* 1.10x */
  ok &= !fit_one_to_one(1920, 1080, 2256, 1504);  /* 3:2, 1.39x taller: upscaled */
  ok &= !fit_one_to_one(1920, 1080, 2560, 1440);  /* 2K: 1.33x, upscaled */
  ok &= !fit_one_to_one(1920, 1080, 3840, 2160);  /* 4K */
  ok &= !fit_one_to_one(1920, 1080, 1920, 1080);  /* already 1:1 */
  ok &= !fit_one_to_one(1920, 1080, 1600, 900);   /* smaller window: shrunk */
  ok &= !fit_one_to_one(0, 0, 1920, 1200);        /* nothing yet */
  printf("%s\n", ok ? "OK" : "WRONG");
  return ok ? 0 : 1;
}
"""


def test_fit_shows_one_to_one_on_a_slightly_larger_screen(tmp_path):
    if shutil.which("gcc") is None:
        pytest.skip("no gcc")
    assert "#define FIT_ONE_TO_ONE_BELOW 1.25" in ENGINE
    c = tmp_path / "fit.c"
    c.write_text(FIT_MAIN.replace("@FN@", _fn("fit_one_to_one")), encoding="utf-8")
    exe = tmp_path / "fit"
    subprocess.run(["gcc", "-O1", "-w", str(c), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
    # Used where Fit letterboxes, and logged once per window size.
    assert "if(fit_one_to_one(src_w, src_h, win_w, win_h))" in ENGINE
    assert "shown 1:1 with a black border" in ENGINE
