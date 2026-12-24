"""v2.22: the Control Center over a frozen picture. engine/cc_redraw.h's rules
compiled on their own (the engine itself is Windows-only; the redraw is
checked on lavapipe in the engine CI: engine_selftest.py --test-freeze-cc)."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
#include <stdio.h>
#include "cc_redraw.h"
int main(void)
{
    double f = 33.3;
    printf("%d %d %d %d\n",
           cc_redraw_needed(true, true, false, 5000, 10, f),     /* live stream: the next frame draws it */
           cc_redraw_needed(true, true, false, 5000, 66.0, f),   /* 2 frames: not yet */
           cc_redraw_needed(true, true, false, 5000, 67.0, f),   /* frozen, contents changed */
           cc_redraw_needed(false, true, false, 0, 5000, f));    /* menu not on screen */
    printf("%d %d %d %d\n",
           cc_redraw_needed(true, false, false, 100, 5000, f),   /* sliding in */
           cc_redraw_needed(true, false, false, 400, 5000, f),   /* in place, nothing changed */
           cc_redraw_needed(true, false, true, 400, 5000, f),    /* closing: until it's gone */
           cc_redraw_needed(true, true, false, 0, 5000, 0));     /* no frame rate */
    printf("%.1f\n", cc_redraw_due(1000, f));
    printf("%d %d %d %d %d %d\n",
           cc_blur_wanted(true, true, false, 1e9),    /* menu open */
           cc_blur_wanted(false, true, false, 1e9),   /* closed */
           cc_blur_wanted(true, true, true, 1e9),     /* Sharpness being changed */
           cc_blur_wanted(true, true, false, 1999),   /* changed just now */
           cc_blur_wanted(true, true, false, 2000),
           cc_blur_wanted(true, false, true, 0));     /* FSR off: Sharpness does nothing */
    return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_cc_redraw_rules(tmp_path):
    src = tmp_path / "h.c"
    src.write_text(HARNESS)
    exe = tmp_path / "h"
    subprocess.run(["gcc", "-Wall", "-Werror", "-I", str(ROOT / "engine"), "-o", str(exe), str(src)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split("\n")
    assert out[0] == "0 0 1 0"
    assert out[1] == "1 0 1 0"
    assert out[2] == "1033.3"
    assert out[3] == "1 0 0 0 1 1"


def test_engine_redraws_only_from_the_no_new_picture_branch():
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert '#include "cc_redraw.h"' in src
    i = src.index("ChiakiFfmpegFrame fr = take_latest();")
    branch = src[i:src.index("last_shown_ms = (long long)now_ms();", i)]
    # The redraw doesn't touch the freeze guard: a frozen stream still
    # reconnects on time with the menu open.
    assert "cc_redraw_needed(" in branch and "last_shown_ms" not in branch
    assert "present_ex(NULL, 0, redraw_src" in branch


def test_a_blur_that_fails_never_costs_the_picture():
    """v2.35. The blur itself is checked on lavapipe in the engine CI
    (engine_selftest.py --test-cc: SDR, Vivid colour and HDR on a normal screen)."""
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    body = src[src.index("static bool draw_picture(const struct pl_frame *img, struct pl_frame *target)\n{"):]
    assert "return render_picture(img, target);" in body[:body.index("\n}\n")]
    assert "bool drawn = draw_picture(&img, &target);" in src
