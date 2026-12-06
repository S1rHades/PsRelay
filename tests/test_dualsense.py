"""DualSense features: settings, the engine's stdin, and the pure C
logic in engine/dualsense.h compiled on its own (the engine itself is
Windows-only; its --test-dualsense runs in the engine CI)."""

import shutil
import subprocess
from pathlib import Path

import pytest

from psrelay.core import engine
from psrelay.core.config import Console, StreamSettings

ROOT = Path(__file__).resolve().parents[1]
HOST = {"nickname": "PS5-1", "regist_key": bytes(16), "rp_key": bytes(range(16)), "target": 1000100}


def lines(s: StreamSettings) -> dict:
    text = engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s)
    return dict(l.split("=", 1) for l in text.splitlines()[:-1])


def test_on_by_default_and_sent_to_the_engine():
    c = lines(StreamSettings())
    assert (c["dualsense"], c["motion"]) == ("1", "1")
    c = lines(StreamSettings(dualsense=False, motion=False))
    assert (c["dualsense"], c["motion"]) == ("0", "0")


def test_old_configs_and_bad_values_keep_them_on():
    s = StreamSettings(dualsense=None, motion="yes").normalised()
    assert (s.dualsense, s.motion) == (True, True)


def test_settings_rows_exist():
    js = (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8")
    assert 'key: "dualsense"' in js and 'key: "motion"' in js


HARNESS = r"""
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "dualsense.h"
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

int main(void)
{
	assert(sizeof(DsEffects) == 47);
	uint8_t l[10] = {1,2,3,4,5,6,7,8,9,10}, r[10] = {0x80,0x81,0x82,0x83,0x84,0x85,0x86,0x87,0x88,0x89};
	DsEffects e;
	DsIntensity in;
	ds_intensity_init(&in);
	ds_trigger_report(&e, ds_intensity_byte(&in), 0x21, l, 0x26, r);
	const uint8_t *b = (const uint8_t *)&e;
	assert(b[0] == 0x0c && b[1] == 0x40 && b[10] == 0x26 && b[11] == 0x80 && b[20] == 0x89);
	assert(b[21] == 0x21 && b[22] == 1 && b[31] == 10 && b[36] == 0);
	ds_intensity_set_trigger(&in, 3); ds_intensity_set_haptic(&in, 2);
	assert(ds_intensity_byte(&in) == 0x92 && in.rumble_gain == 0.5f);
	ds_intensity_set_trigger(&in, 0); ds_intensity_set_haptic(&in, 0);
	assert(ds_intensity_byte(&in) == 0xFF && in.rumble_gain == 0.0f);
	ds_intensity_set_trigger(&in, 2); ds_intensity_set_haptic(&in, 3); ds_intensity_set_haptic(&in, 1);
	assert(ds_intensity_byte(&in) == 0x60);
	ds_trigger_clear(&e, 0);
	assert(b[0] == 0x0c && b[10] == DS_TRIGGER_OFF && b[21] == DS_TRIGGER_OFF && b[11] == 0 && b[22] == 0);

	int16_t pkt[60];
	for(int k = 0; k < 30; k++)
		pkt[2 * k] = pkt[2 * k + 1] = (int16_t)(8000 * sin(2 * M_PI * 200 * k / DS_HAPTICS_RATE));
	static int16_t out[30 * 16 * 4];
	DsHapticsResampler rs = { 0 };
	size_t n = ds_haptics_to_quad48k(&rs, pkt, 30, out);
	assert(n == 480);
	for(size_t i = 0; i < n; i++)
		assert(out[4 * i] == 0 && out[4 * i + 1] == 0);
	for(int k = 0; k < 30; k++)
		assert(out[4 * (16 * k + 15) + 2] == pkt[2 * k] && out[4 * (16 * k + 15) + 3] == pkt[2 * k + 1]);
	// the next packet joins the last sample smoothly
	int16_t step[2] = { 16000, -16000 };
	n = ds_haptics_to_quad48k(&rs, step, 1, out);
	assert(n == 16 && out[4 * 15 + 2] == 16000 && out[4 * 15 + 3] == -16000);
	assert(out[2] > pkt[58] - 1 && out[2] < 16000);
	int16_t ext[4] = { 32767, -32768, -32768, 32767 };
	DsHapticsResampler rs2 = { 0 };
	n = ds_haptics_to_quad48k(&rs2, ext, 2, out);
	assert(out[4 * 31 + 2] == -32768 && out[4 * 31 + 3] == 32767);

	int16_t silent[60] = { 0 }, faint[60];
	for(int k = 0; k < 60; k++) faint[k] = 30;
	assert(ds_haptics_rumble(silent, 30) == 0);
	assert(ds_haptics_rumble(faint, 30) == 0);   // below chiaki-ng's floor
	for(int k = 0; k < 60; k++) faint[k] = 60;
	assert(ds_haptics_rumble(faint, 30) == 512); // just above: lifted to 1 << 9
	uint16_t s = ds_haptics_rumble(pkt, 30);
	assert(s > 9000 && s < 11000);
	int16_t loud[60];
	for(int k = 0; k < 60; k++) loud[k] = -32768;
	assert(ds_haptics_rumble(loud, 30) == 65535);

	assert(ds_is_dualsense_id(0x054c, 0x0ce6) && ds_is_dualsense_id(0x054c, 0x0df2));
	assert(!ds_is_dualsense_id(0x054c, 0x09cc) && !ds_is_dualsense_id(0x045e, 0x0ce6));
	assert(ds_is_haptics_device("Speakers (DualSense Wireless Controller)"));
	assert(ds_is_haptics_device("Speakers (Wireless Controller)"));
	assert(!ds_is_haptics_device("Headset Earphone (Xbox Wireless Controller)"));
	assert(!ds_is_haptics_device("Speakers (Realtek(R) Audio)") && !ds_is_haptics_device(NULL));
	puts("DS_LOGIC_OK");
	return 0;
}
"""


@pytest.mark.skipif(not (shutil.which("cc") or shutil.which("gcc")), reason="no C compiler")
def test_dualsense_logic_in_c(tmp_path):
    src = tmp_path / "ds_test.c"
    src.write_text(HARNESS)
    exe = tmp_path / "ds_test"
    cc = shutil.which("cc") or shutil.which("gcc")
    subprocess.run([cc, "-std=c11", "-D_DEFAULT_SOURCE", "-Wall", "-Werror", "-I", str(ROOT / "engine"), str(src), "-o", str(exe), "-lm"],
                   check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "DS_LOGIC_OK" in out.stdout
