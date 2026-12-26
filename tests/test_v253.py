"""v2.53: the third round of polish."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
WEB = ROOT / "psrelay" / "ui" / "web"


def test_what_is_said_over_the_game_is_in_every_language():
    words = (ROOT / "engine" / "cc_words.h").read_text(encoding="utf-8")
    said = [s for call in re.findall(r"note_say\((.*?), \d+\);", ENGINE) for s in re.findall(r'L"([^"]+)"', call)]
    assert len(said) == 5
    for s in said:
        assert f'{{L"{s}", ' in words, s


def test_a_lost_sound_output_falls_back_once():
    poll = ENGINE[ENGINE.index("static void sound_rescue"):ENGINE.index("static void audio_settings_cb")]
    assert "sound_lost = false;" in poll and poll.index("sound_rescue();") < poll.index("atomic_load(&sound_next)")
    assert "CCSET sound_output" not in poll[:poll.index("static void sound_poll")]  # the choice is kept


def test_engine_notices_have_their_words():
    words = (WEB / "words.js").read_text(encoding="utf-8")
    known = {line.split("|")[0] for line in words.splitlines()}
    for m in re.findall(r'say\("NOTICE ((?:[^"\\]|\\.)+)"((?:\s*"[^"]+")*)', ENGINE):
        text = (m[0] + "".join(re.findall(r'"([^"]+)"', m[1]))).replace("%s", "{}")
        assert text in known, text
