"""v2.54: what the logs of 24 to 26 Dec 2026 showed: Wi-Fi that dozes off in
quiet scenes, a slow graphics chip that recovers, and a data offer that comes
too late to be worth waiting for."""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from psrelay.core import report
from tests.test_libchiaki_video import _patcher, _src

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")


def _run(tmp_path, block, main):
    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    part = re.search(rf"// {block}_BEGIN.*?// {block}_END", SRC, re.S).group(0)
    c = tmp_path / "t.c"
    c.write_text("#include <stdio.h>\n#include <stdbool.h>\n#include <assert.h>\n" + part + "\nint main(void)\n{\n" + main + "\nreturn 0;\n}\n", encoding="utf-8")
    subprocess.run(["gcc", "-Wall", "-Werror", "-o", str(tmp_path / "t"), str(c)], check=True)
    r = subprocess.run([str(tmp_path / "t")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_three_pauses_in_a_minute_are_a_dozing_wifi(tmp_path):
    _run(tmp_path, "DOZE", """
    Doze d = {0};
    assert(!wifi_dozes(&d, 120, 1000) && !wifi_dozes(&d, 120, 11000));
    assert(!wifi_dozes(&d, 20, 12000));   /* ordinary packets don't count */
    assert(!wifi_dozes(&d, 1500, 13000)); /* nor does a blackout, or a game without sound */
    assert(wifi_dozes(&d, 120, 21000));
    Doze rare = {0};
    for(int i = 1; i < 20; i++)
        assert(!wifi_dozes(&rare, 120, i * 31000.0));
    """)


def test_the_upscaling_comes_back_only_when_the_chip_is_fast_again(tmp_path):
    _run(tmp_path, "STEP_UP", """
    StepUp s = {0};
    for(int i = 0; i < 60 * 600; i++)
        assert(!step_up(&s, 6.0, 0, 60));  /* still slow: never, however long */
    int n = 0;
    while(!step_up(&s, 2.5, 0, 60))
        n++;
    assert(n == 60 * 60);               /* a minute of fast drawing */
    s = (StepUp){0};
    for(n = 0; n < 60 * 600 && !step_up(&s, n < 90 ? 6.0 : 2.5, 0, 60); n++) ;
    assert(n < 60 * 63);                /* slow for only a second and a half: it still comes back */
    s = (StepUp){0};
    for(int i = 0; i < 60 * 600; i++)   /* fast for 50 s at a time isn't enough */
        assert(!step_up(&s, i % 3000 ? 2.5 : 6.0, 0, 60) || !"came back too soon");
    """)


def test_the_engine_wires_them_in():
    assert "psrelay_state_every_ms = 25;" in SRC and SRC.count("wifi_dozes(&") == 1
    assert "step_ups < 2" in SRC and "set_upscale(cfg.upscale);" in SRC
    assert "upscale_level == 3 && atomic_exchange(&fsr_rebuild, false)" in SRC  # a sharpness picked meanwhile isn't lost
    assert "GetSystemPowerStatus" in SRC and "[psrelay] power:" in SRC


def _patched(tmp_path, *names):
    src = _src()
    if src is None:
        pytest.skip("no chiaki-ng source")
    shutil.copytree(src / "lib", tmp_path / "lib")
    m = _patcher()
    for name in names:
        getattr(m, name)(tmp_path)
    return m


HARNESS = r"""
#include <chiaki/feedbacksender.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
extern volatile int psrelay_state_every_ms;
static volatile int sent;
ChiakiErrorCode chiaki_takion_send_feedback_state(ChiakiTakion *t, ChiakiSeqNum16 n, ChiakiFeedbackState *s) { sent++; return CHIAKI_ERR_SUCCESS; }
ChiakiErrorCode chiaki_takion_send_feedback_history(ChiakiTakion *t, ChiakiSeqNum16 n, uint8_t c, uint8_t *b, size_t z) { return CHIAKI_ERR_SUCCESS; }
int main(void)
{
	static ChiakiTakion t;
	static ChiakiFeedbackSender f;
	if(chiaki_feedback_sender_init(&f, &t) != CHIAKI_ERR_SUCCESS)
		return 1;
	usleep(1000000);
	int a = sent;
	psrelay_state_every_ms = 25;
	usleep(1000000);
	int b = sent - a;
	chiaki_feedback_sender_fini(&f);
	printf("%d %d\n", a, b);
	return 0;
}
"""


def test_the_controller_state_repeats_faster_only_when_asked(tmp_path):
    m = _patched(tmp_path, "patch_state_every")
    p = tmp_path / "lib" / "src" / "feedbacksender.c"
    text = p.read_text(encoding="utf-8")
    m.patch_state_every(tmp_path)
    assert p.read_text(encoding="utf-8") == text  # a second run changes nothing
    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    (tmp_path / "h.c").write_text(HARNESS, encoding="utf-8")
    files = [str(tmp_path / "lib" / "src" / f) for f in ("feedbacksender.c", "feedback.c", "controller.c", "thread.c", "time.c", "log.c")]
    r = subprocess.run(["gcc", "-w", "-ffunction-sections", "-Wl,--gc-sections", f"-I{tmp_path}/lib/include", "-o", str(tmp_path / "h"), str(tmp_path / "h.c"), *files,
                        "-lpthread", "-lm", *(["-lws2_32"] if os.name == "nt" else [])], capture_output=True, text=True)
    if "No such file" in r.stderr:
        pytest.skip("libchiaki's own dependencies aren't here")
    assert r.returncode == 0, r.stderr[-2000:]
    slow, fast = map(int, subprocess.run([str(tmp_path / "h")], capture_output=True, text=True).stdout.split())
    assert 3 <= slow <= 5 and 20 <= fast <= 41  # Windows rounds a wait up to 15.6 ms steps


def test_a_late_data_offer_is_given_up_after_ten_seconds(tmp_path):
    m = _patched(tmp_path, "patch_session", "patch_psn_connect", "patch_psn_punch", "patch_psn_answer", "patch_offer_wait")
    hp = tmp_path / "lib" / "src" / "remote" / "holepunch.c"
    text = hp.read_text(encoding="utf-8")
    m.patch_offer_wait(tmp_path)
    assert hp.read_text(encoding="utf-8") == text
    assert "#define PSRELAY_DATA_OFFER_SEC 10" in text
    assert "(port_type == CHIAKI_HOLEPUNCH_PORT_TYPE_DATA ? PSRELAY_DATA_OFFER_SEC : PSRELAY_PUNCH_TIMEOUT_SEC) * 1000" in text
    assert "took too long to send its details" in (tmp_path / "lib" / "src" / "session.c").read_text(encoding="utf-8")


def _stream(quiet_gap, busy_gap, kind="wifi"):
    r = report.StreamReport("PS5", engine="psrelay", route="away", settings={"fps": 30, "bitrate_mbps": 40, "codec": "h265"})
    r.network = {"kind": kind}
    r.feed_line("READY")
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    r.first_frame = time.time() - 1800
    for i in range(60):
        for mbps, gap in ((2, quiet_gap if i % 2 else 20), (21, busy_gap)):
            r.feed_line(f"STATS fps=30.0 mbps={mbps} loss=0.0100 lost=40 fec_fail=30 rtt_ms=60 decode=hw res=1920x1080 audio_gap_max_ms={gap}")
    return r.summary()


def test_pauses_only_in_quiet_scenes_are_the_wifis_not_the_bitrates():
    s = _stream(120, 30)
    assert s["cause"]["part"] == "wifi" and "quiet scenes" in s["cause"]["why"] and s["fix"] is None
    assert not any("bitrate" in t for t in s["tips"])
    tip = next(t for t in s["tips"] if "couldn't be repaired" in t)
    words = (ROOT / "psrelay" / "ui" / "web" / "words.js").read_text(encoding="utf-8")
    assert "\n1.4" + tip[tip.index(" frames a minute"):] + "|" in words  # the whole tip has its translations


@pytest.mark.parametrize("args", [(120, 120), (20, 20), (120, 30, "wired")])
def test_other_streams_keep_their_advice(args):
    s = _stream(*args)
    assert s["cause"] is None or "quiet scenes" not in s["cause"]["why"]
    assert any("lower bitrate" in t for t in s["tips"])
