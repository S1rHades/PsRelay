"""v2.53: the third round of polish."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
WEB = ROOT / "psrelay" / "ui" / "web"


def test_what_is_said_over_the_game_is_in_every_language():
    words = (ROOT / "engine" / "cc_words.h").read_text(encoding="utf-8")
    said = [s for call in re.findall(r"note_say\((.*?), \d+\);", ENGINE) for s in re.findall(r'L"([^"]+)"', call)]
    assert len(said) == 5
    for s in said:
        assert f'{{L"{s}", ' in words, s


def test_a_lost_sound_output_falls_back_until_one_opens():
    poll = ENGINE[ENGINE.index("static void sound_rescue"):ENGINE.index("static void audio_settings_cb")]
    rescue, switch = poll.split("static void sound_poll")
    assert rescue.index("next = now_ms() + 1000") < rescue.index("sound_lost = false;")  # only once one is open
    assert "sound_lost = false;" in switch and switch.index("sound_rescue();") < switch.index("atomic_load(&sound_next)")
    assert "CCSET sound_output" not in rescue  # the choice is kept


GONE = r"""
#include <stdio.h>
#include "pad_gone.h"
/* A controller, none for `ms`, a controller again: what is said, asked every 10 ms. */
static void run(double ms, bool playing)
{
	PadGone g = {0};
	int gone = 0, back = 0;
	for(double t = 1000; t < 1000 + ms + 200; t += 10)
	{
		int r = pad_gone(&g, t < 1100 || t >= 1100 + ms, playing, t);
		gone += r > 0;
		back += r < 0;
	}
	printf("%d%d ", gone, back);
}
int main(void)
{
	run(1000, true); run(2000, true); run(9000, true); run(9000, false);
	PadGone never = {0};
	int said = 0;
	for(double t = 1000; t < 9000; t += 10) said += pad_gone(&never, false, true, t) != 0;
	printf("%d\n", said);
	return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_a_lost_controller_is_said_once(tmp_path):
    (tmp_path / "g.c").write_text(GONE)
    subprocess.run(["gcc", "-Wall", "-Werror", "-I", str(ROOT / "engine"), "-o", str(tmp_path / "g"), str(tmp_path / "g.c")], check=True)
    said = subprocess.run([str(tmp_path / "g")], capture_output=True, text=True).stdout.split()
    # 1 s without (Bluetooth to a cable): nothing. 2 s and 9 s: once, and once when back.
    # Before the game shows, and when there never was one: nothing.
    assert said == ["00", "11", "11", "00", "0"]


def test_the_buttons_page_has_its_lines():
    guides, words = ((WEB / f).read_text(encoding="utf-8") for f in ("guides.js", "words.js"))
    known = {line.split("|")[0] for line in words.splitlines()}
    does = re.findall(r'\w+: "([^"]+)"', re.search(r"const DOES = \{(.*?)\};", guides)[1])
    assert len(does) == 9
    for d in does:  # said after the button's name, so with a small first letter
        assert d in known and d[0].lower() + d[1:] + "." in known, d


def test_engine_notices_have_their_words():
    words = (WEB / "words.js").read_text(encoding="utf-8")
    known = {line.split("|")[0] for line in words.splitlines()}
    for m in re.findall(r'say\("NOTICE ((?:[^"\\]|\\.)+)"((?:\s*"[^"]+")*)', ENGINE):
        text = (m[0] + "".join(re.findall(r'"([^"]+)"', m[1]))).replace("%s", "{}")
        assert text in known, text
