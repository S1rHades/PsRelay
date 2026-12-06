"""Microphone to the PS5: settings, the engine's stdin, and the pure C logic
in engine/mic.h compiled on its own with libopus at libchiaki's encoder
settings (the engine itself is Windows-only; its --test-mic runs in the
engine CI)."""

import ctypes.util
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


def test_on_and_muted_by_default():
    c = lines(StreamSettings())
    assert (c["mic"], c["mic_start"], c["mic_device"]) == ("1", "0", "")
    c = lines(StreamSettings(mic=False, mic_start=True, mic_device="Headset"))
    assert (c["mic"], c["mic_start"], c["mic_device"]) == ("0", "1", "Headset")


def test_old_configs_and_bad_values():
    s = StreamSettings(mic=None, mic_start="yes", mic_device=7).normalised()
    assert (s.mic, s.mic_start, s.mic_device) == (True, False, "")
    # One line on the engine's stdin, whatever was typed into config.json.
    s = StreamSettings(mic_device="  Head\nset\r\n  Mic ").normalised()
    assert s.mic_device == "Head set Mic"


def test_settings_rows_exist():
    js = (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8")
    assert 'key: "mic"' in js and 'key: "mic_start"' in js


def test_engine_reads_the_keys_and_runs_the_self_test_in_ci():
    c = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
    for k in ('"mic"', '"mic_start"', '"mic_device"', '"--test-mic"'):
        assert k in c
    assert "--test-mic" in (ROOT / ".github/actions/build-engine/action.yml").read_text(encoding="utf-8")


HARNESS = r"""
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <opus/opus.h>
#include "mic.h"
#include "dualsense.h"
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static OpusEncoder *enc;
static OpusDecoder *dec;
static int packets, bad, crossings, out_samples;
static double in_e, out_e;
static int16_t last;

static void emit(int16_t *frame, void *user)
{
	(void)user;
	uint8_t pkt[64];
	int r = opus_encode(enc, frame, MIC_FRAME, pkt, 40);
	packets++;
	if(r != 40) { bad++; return; }
	int16_t out[MIC_FRAME * 2];
	int n = opus_decode(dec, pkt, r, out, MIC_FRAME, 0);
	if(n != MIC_FRAME || packets <= 10) return;
	for(int i = 0; i < n; i++)
	{
		int16_t v = out[2 * i];
		out_e += (double)v * v;
		if((v >= 0) != (last >= 0)) crossings++;
		last = v;
		out_samples++;
	}
}

int main(void)
{
	int err;
	enc = opus_encoder_create(MIC_RATE, MIC_CHANNELS, OPUS_APPLICATION_RESTRICTED_LOWDELAY, &err);
	assert(err == OPUS_OK);
	dec = opus_decoder_create(MIC_RATE, MIC_CHANNELS, &err);
	assert(err == OPUS_OK);
	opus_encoder_ctl(enc, OPUS_SET_BITRATE(40 * 8 * MIC_RATE / MIC_FRAME));
	opus_encoder_ctl(enc, OPUS_SET_VBR(0));
	opus_encoder_ctl(enc, OPUS_SET_SIGNAL(OPUS_SIGNAL_MUSIC));
	opus_encoder_ctl(enc, OPUS_SET_PHASE_INVERSION_DISABLED(1));

	static int16_t tone[MIC_RATE * 2];
	for(int i = 0; i < MIC_RATE; i++)
	{
		int16_t v = (int16_t)(8000.0 * sin(2.0 * M_PI * 1000.0 * i / MIC_RATE));
		tone[2 * i] = tone[2 * i + 1] = v;
		if(i >= 10 * MIC_FRAME) in_e += (double)v * v;
	}
	// Uneven pieces, as a sound card hands them over.
	static const int pieces[] = {441 * 2, 1024 * 2, 7 * 2, 960 * 2, 3 * 2, 480 * 2};
	MicFramer f;
	mic_framer_reset(&f);
	size_t at = 0, total = sizeof(tone) / sizeof(tone[0]);
	int frames = 0;
	for(int k = 0; at < total; k++)
	{
		size_t n = (size_t)pieces[k % 6];
		if(n > total - at) n = total - at;
		frames += mic_framer_push(&f, tone + at, n, emit, NULL);
		at += n;
	}
	double hz = crossings / 2.0 / (out_samples / (double)MIC_RATE);
	double level = sqrt(out_e / in_e);
	printf("frames=%d packets=%d bad=%d hz=%.1f level=%.2f\n", frames, packets, bad, hz, level);
	assert(frames == 100 && packets == 100 && bad == 0 && f.fill == 0);
	assert(hz > 950 && hz < 1050);
	assert(level > 0.5 && level < 1.5);

	// Mute / unmute: "mic connect" on the first unmute only; libchiaki's
	// toggle argument is "muted now" (true unmutes).
	MicState st = {.enabled = true};
	MicPlan p = mic_toggle(&st);
	assert(p.steps == (MIC_DO_OPEN | MIC_DO_CONNECT | MIC_DO_TOGGLE | MIC_DO_LED) && p.toggle_arg);
	mic_done(&st, &p);
	assert(st.live && st.connected);
	p = mic_toggle(&st);
	assert(p.steps == (MIC_DO_TOGGLE | MIC_DO_CLOSE | MIC_DO_LED) && !p.toggle_arg);
	mic_done(&st, &p);
	assert(!st.live);
	p = mic_toggle(&st);
	assert(p.steps == (MIC_DO_OPEN | MIC_DO_TOGGLE | MIC_DO_LED));
	// No device: stays muted, nothing sent.
	mic_open_failed(&st);
	assert(!st.live);
	MicState off = {.enabled = false};
	assert(mic_toggle(&off).steps == 0);

	// Which input device.
	const char *names[] = {"Microphone (Realtek Audio)", "Headset Microphone (Xbox Wireless Controller)",
			"Headset Microphone (DualSense Wireless Controller)", "Microphone (USB Headset)"};
	assert(mic_pick(names, 4, "") == 2);           // a DualSense's own mic
	assert(mic_pick(names, 4, "usb head") == 3);   // asked for by name, any case
	assert(mic_pick(names, 4, "nothing") == 2);
	assert(mic_pick(names, 2, NULL) == -1);         // Windows' default
	const char *ds4[] = {"Microphone (Wireless Controller)"};
	assert(mic_pick(ds4, 1, "") == 0);

	// The DualSense's mic light (chiaki-ng's SetDualsenseMic).
	DsEffects e;
	const uint8_t *b = (const uint8_t *)&e;
	ds_mic_report(&e, true);
	assert(b[0] == 0 && b[1] == 0x03 && b[8] == 0x01 && b[9] == 0x08 && b[10] == 0 && b[46] == 0);
	ds_mic_report(&e, false);
	assert(b[1] == 0x03 && b[8] == 0 && b[9] == 0);
	puts("MIC_LOGIC_OK");
	return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc") or not ctypes.util.find_library("opus"), reason="needs gcc and libopus")
def test_framing_opus_frames_and_mute_steps(tmp_path):
    src = tmp_path / "mic_harness.c"
    src.write_text(HARNESS)
    exe = tmp_path / "mic_harness"
    r = subprocess.run(["gcc", "-std=c11", "-D_DEFAULT_SOURCE", "-O1", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "engine"),
                        "-o", str(exe), str(src), "-lopus", "-lm"], capture_output=True, text=True)
    if r.returncode and "opus/opus.h" in r.stderr:
        pytest.skip("libopus headers not installed")
    assert r.returncode == 0, r.stderr
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "MIC_LOGIC_OK" in out.stdout


def test_report_counts_mic_use():
    from psrelay.core.report import StreamReport

    r = StreamReport("PS5")
    for line in ("READY", "MIC on", "MIC muted", "MIC on", "MIC none"):
        r.feed_line(line)
    assert (r.mic_uses, r.mic_missing) == (2, True)
