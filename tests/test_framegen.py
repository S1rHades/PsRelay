"""Frame generation (v1.94): the setting, the engine's stdin, and the pure C
rules in engine/framegen.h compiled on their own (the engine is Windows-only;
its blend is checked on lavapipe in the engine CI, scripts/engine_selftest.py
--frame-gen)."""

import shutil
import subprocess
from pathlib import Path

import pytest

from psrelay.core import engine
from psrelay.core.config import Console, StreamSettings
from psrelay.core.runner import study_settings

ROOT = Path(__file__).resolve().parents[1]
HOST = {"nickname": "PS5-1", "regist_key": bytes(16), "rp_key": bytes(range(16)), "target": 1000100}


def lines(s: StreamSettings) -> dict:
    text = engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s)
    return dict(l.split("=", 1) for l in text.splitlines()[:-1])


def test_off_by_default_and_sent_to_the_engine():
    assert lines(StreamSettings())["frame_gen"] == "off"
    assert lines(StreamSettings(frame_gen="linear"))["frame_gen"] == "linear"


def test_unknown_values_mean_off():
    for v in ("flow", None, True, "", "LINEAR"):
        assert StreamSettings(frame_gen=v).normalised().frame_gen == "off"


def test_in_the_stream_summary():
    assert study_settings(StreamSettings(frame_gen="linear").normalised())["frame_gen"] == "linear"


def test_settings_row_under_more_connection_settings():
    js = (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8")
    row = next(l for l in js.splitlines() if 'key: "frame_gen"' in l)
    assert 'adv: "netadv"' in row and "pc: true" in row
    assert '["off", "Off"], ["linear", "On"]' in row  # Off then On, like every switch
    assert "17 ms" in row  # the cost is said where the choice is made


HARNESS = r"""
#include <stdio.h>
#include "framegen.h"
int main(void)
{
    float ts[2];
    printf("%d %d %d %d %d\n", fg_display_ok(60, 30), fg_display_ok(59.94, 30), fg_display_ok(60, 60),
           fg_display_ok(120, 60), fg_display_ok(0, 30));
    printf("%d %d %d\n", fg_mode(false, 144, 30), fg_mode(true, 144, 30), fg_mode(true, 60, 60));
    printf("%d %d %d %d %d\n",
           fg_should_blend(FG_ON, true, 1000, 1033.3, 33.3, false),  /* the next frame */
           fg_should_blend(FG_ON, true, 1000, 1100, 33.3, false),    /* after a held frame */
           fg_should_blend(FG_ON, false, 0, 1033.3, 33.3, false),    /* nothing shown yet */
           fg_should_blend(FG_ON, true, 1000, 1033.3, 33.3, true),   /* Control Center open */
           fg_should_blend(FG_DISPLAY_TOO_SLOW, true, 1000, 1033.3, 33.3, false));
    printf("%.1f\n", fg_real_due(1000, 33.4));
    fg_timestamps(FG_MID, ts);
    printf("%.2f %.2f ", ts[0], ts[1]);
    fg_timestamps(1.0f, ts);
    printf("%.2f %.2f\n", ts[0], ts[1]);
    return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_framegen_rules(tmp_path):
    src = tmp_path / "h.c"
    src.write_text(HARNESS)
    exe = tmp_path / "h"
    subprocess.run(["gcc", "-std=c11", "-Wall", "-Werror", "-I", str(ROOT / "engine"), str(src), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
    assert out[0] == "1 1 0 1 1"  # 59.94 Hz still doubles 30 fps; 60 fps needs 120 Hz; unknown = 60 Hz
    assert out[1] == "0 1 2"  # off, on, screen too slow
    assert out[2] == "1 0 0 0 0"
    assert out[3] == "1016.7"  # the frame itself: half a frame after the in-between
    assert out[4] == "-0.50 0.50 -1.00 0.00"  # 50/50, then the new frame alone
