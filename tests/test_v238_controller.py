"""v2.38: controller test, vibration and trigger strength, light bar, stick rest zone, sound balance, mic check."""
import math
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from psrelay.core import engine
from psrelay.core.config import Console, StreamSettings
from psrelay.input.gamepad import Gamepad
from psrelay.input.miccheck import level, pick

ROOT = Path(__file__).resolve().parents[1]
HOST = {"nickname": "PS5-1", "regist_key": bytes(16), "rp_key": bytes(range(16)), "target": 1000100}


def lines(**kw) -> dict:
    text = engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, StreamSettings(**kw))
    return dict(x.split("=", 1) for x in text.splitlines()[:-1])


def test_the_engine_gets_each_choice_and_bad_ones_fall_back():
    c = lines(vibration="weak", triggers="medium", light_bar="7a5cff", stick_rest=10, sound="night")
    assert [c[k] for k in ("vibration", "triggers", "light_bar", "stick_rest", "sound")] == ["weak", "medium", "7a5cff", "10", "night"]
    c = lines(vibration="huge", triggers=None, light_bar="nope", stick_rest=99, sound=3)
    assert [c[k] for k in ("vibration", "triggers", "light_bar", "stick_rest", "sound")] == ["strong", "strong", "", "0", "normal"]
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert all(f'strcmp(k, "{k}")' in src for k in ("vibration", "triggers", "light_bar", "stick_rest", "sound"))


def test_the_mic_check_uses_the_stream_s_microphone():
    names = ["Headset (Xbox Wireless Controller)", "Microphone Array", "Headset Microphone (DualSense Wireless Controller)"]
    assert pick(names) == names[2] and pick(names, "array") == names[1] and pick(names[:2]) is None


def test_mic_levels():
    assert level([]) == 0 and level([0, 3, -5]) == 0
    assert level([-32768]) == 100 and 55 < level([3277]) < 65  # -20 dB


def test_a_controller_s_state_and_no_menu_presses_while_testing():
    pad = SimpleNamespace(get_axis=lambda i: [3277, 0, 0, -32767, 0, 32767][i], get_button=lambda b: b == 0)
    assert Gamepad.state(pad, {0: "cross", 1: "circle"}) == {"on": ["cross", "r2"], "l": [10, 0], "r": [0, -100], "t": [0, 100]}
    got = []
    gp = Gamepad(got.append)
    gp._emit("cross")
    gp.watch = lambda st: None
    gp._emit("circle")
    assert got == ["cross"]


C = r"""
#include <assert.h>
#include <stdio.h>
#include "dualsense.h"
#include "soundshape.h"

static double loud(int mode, double hz, double amp)
{
	static int16_t b[48000 * 2];
	SoundShape s = { 0 };
	for(int i = 0; i < 48000; i++) b[2 * i] = b[2 * i + 1] = (int16_t)(amp * sin(6.283185307 * hz * i / 48000));
	for(int at = 0; at < 48000; at += 480) sound_shape(&s, mode, b + 2 * at, 480, 2, 48000);
	double e = 0;
	for(int i = 24000; i < 48000; i++) e += (double)b[2 * i] * b[2 * i];
	return 20 * log10(sqrt(e / 24000) * 1.41421356 / amp);
}

int main(void)
{
	assert(ds_weaker(1, 3) == 3 && ds_weaker(3, 1) == 3 && ds_weaker(0, 1) == 0 && ds_weaker(2, 2) == 2);
	assert(ds_led_is_plain(0x000040) && !ds_led_is_plain(0x400000) && !ds_led_is_plain(0x102040));
	int16_t x = 1500, y = -1500;
	stick_rest(&x, &y, 10); assert(x == 0 && y == 0);
	x = 32767; y = 0; stick_rest(&x, &y, 20); assert(x > 32700 && y == 0);
	x = -32768; y = -32768; stick_rest(&x, &y, 5); assert(x < -32700 && y < -32700);
	x = 100; y = 50; stick_rest(&x, &y, 0); assert(x > 98 && y > 48);
	assert(fabs(loud(SOUND_NORMAL, 1000, 9000)) < 0.05);
	printf("%.1f %.1f %.1f %.1f %.1f\n", loud(SOUND_NIGHT, 1000, 300), loud(SOUND_NIGHT, 1000, 32000),
		loud(SOUND_VOICES, 60, 8000), loud(SOUND_VOICES, 2500, 8000), loud(SOUND_VOICES, 12000, 8000));
	return 0;
}
"""


@pytest.mark.skipif(not (shutil.which("cc") or shutil.which("gcc")), reason="no C compiler")
def test_the_engine_s_own_sums(tmp_path):
    src = tmp_path / "t.c"
    src.write_text(C)
    cc = shutil.which("cc") or shutil.which("gcc")
    subprocess.run([cc, "-std=c11", "-D_DEFAULT_SOURCE", "-Wall", "-Werror", "-I", str(ROOT / "engine"), str(src), "-o", str(tmp_path / "t"), "-lm"], check=True)
    quiet, full, bass, speech, treble = map(float, subprocess.run([str(tmp_path / "t")], capture_output=True, text=True, check=True).stdout.split())
    assert quiet > 7 and full < -9  # night: whispers up, explosions down
    assert bass < -5 and 4 < speech < 6 and abs(treble) < 1.5  # voices
    assert not math.isnan(full)
