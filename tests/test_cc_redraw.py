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


def test_engine_redraws_only_from_the_no_new_picture_branch():
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert '#include "cc_redraw.h"' in src
    i = src.index("ChiakiFfmpegFrame fr = take_latest();")
    branch = src[i:src.index("last_shown_ms = (long long)now_ms();", i)]
    # The redraw doesn't touch the freeze guard: a frozen stream still
    # reconnects on time with the menu open.
    assert "cc_redraw_needed(" in branch and "last_shown_ms" not in branch
    assert "present_ex(NULL, 0, redraw_src" in branch


def test_the_game_is_blurred_behind_the_menu_but_not_while_changing_sharpness():
    """v2.35. The blur itself is checked on lavapipe in the engine CI
    (engine_selftest.py --test-cc)."""
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    rule = src[src.index("static bool cc_blurs(void)"):src.index("// Carry out what an input asked for.")]
    assert "!cc_is_open()" in rule and "cc.adjusting && cc.focus == CC_FSR" in rule and "cc_sharp_ms" in rule
    assert "return render_picture(img, target);" in rule  # the blur failing never costs the picture
    assert "bool drawn = draw_picture(&img, &target);" in src
