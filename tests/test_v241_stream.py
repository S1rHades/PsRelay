"""v2.41, during a stream: the Control Center in the menus' languages and with
the menus' symbols, the screen left on, and one clock."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
LAYOUT = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")
WORDS = (ROOT / "engine" / "cc_words.h").read_text(encoding="utf-8")
STRING = r'L"((?:[^"\\]|\\.)*)"'
ROWS = re.findall(r"^\t\{" + r",\s*".join([STRING] * 4) + r"\},$", WORDS, re.M)
INTER, DEJAVU = "/usr/share/fonts/opentype/inter/Inter-{}.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf"
needs_gcc = pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    exe = tmp_path_factory.mktemp("cc") / "cc"
    subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-Werror", "-o", str(exe), str(ROOT / "tests" / "cc_harness.c"), "-lm"], check=True)
    return exe


def items(harness, *args, **env):
    out = subprocess.run([str(harness), *map(str, args)], capture_output=True, text=True, check=True, env={**os.environ, **env}).stdout
    return [json.loads(x) for x in out.splitlines()]


def test_every_row_is_whole_and_keeps_its_numbers():
    assert len(ROWS) == WORDS.count("\t{L\"") > 100
    assert len({r[0] for r in ROWS}) == len(ROWS)
    for row in ROWS:
        assert all(row), row
        want = re.findall(r"%(?:\.\d)?[a-z]+|%%", row[0])
        for other in row[1:]:
            assert re.findall(r"%(?:\.\d)?[a-z]+|%%", other) == want, row


def test_every_word_of_the_control_center_is_in_the_list():
    known = {r[0] for r in ROWS}
    names = {"PS5", "A", "B", "Mbps", "%.1f Mbps", "%d Mbps", " .,iIl"}  # as they are in every language
    code = re.sub(r"//.*", "", LAYOUT)
    said = {s for s in re.findall(STRING, code) if re.search(r"[A-Z][a-z]|^in a|^lost$", s)}
    assert said - known - names == set()


@needs_gcc
@pytest.mark.parametrize("lang", ["en", "fr", "de", "ar"])
def test_words_dont_run_into_each_other(harness, lang):
    ImageFont = pytest.importorskip("PIL.ImageFont")
    from PIL import features

    if not Path(INTER.format("Regular")).exists() or not Path(DEJAVU.format("")).exists() or not features.check("raqm"):
        pytest.skip("needs the Inter and DejaVu fonts")

    def box(d):
        arabic = re.search("[\u0600-\u06ff]", d["text"])
        # (Segoe UI, which Windows has, is a little narrower than both.)
        name = DEJAVU.format("-Bold" if d["bold"] else "") if arabic else INTER.format("SemiBold" if d["bold"] else "Regular")
        w = ImageFont.truetype(name, 100).getlength(d["text"]) * d["size"] / 100 * (0.85 if arabic else 0.96)
        x = d["x"] - w * d["align"] / 2
        return x, x + w, d["y"] + d["size"] * 0.25, d["y"] + d["size"]

    screens = [items(harness, "layout", 1920, 1080, 2, 1, CC_LANG=lang, CC_SLOTS="", CC_TIMER="60", CC_CLOCK="11:47 PM"),
               items(harness, "layout", 1920, 1080, 5, 0, 0, 3, CC_LANG=lang),
               items(harness, "layout", 1920, 1080, 4, 0, 0, 0, 0, 2, CC_LANG=lang, CC_QUALITY_OPEN="1"),
               items(harness, "layout", 1920, 1080, 4, 0, 1, 0, 0, 2, CC_LANG=lang),
               items(harness, "layout", 1920, 1080, 4, 0, 1, CC_LANG=lang, CC_ASKING="40")]
    for a in (("top", 1), ("side", 1), ("battery", 0), ("battery", 1), ("battery", 105), ("battery", 112), ("weak", 0), ("weak", 1),
              ("hold", 0), ("hold", 1), ("blocked", 0), ("blocked", 1), ("volume", 100)):
        screens.append(items(harness, "small", *a, CC_LANG=lang, CC_CLOCK="11:47 PM", **({"CC_SHOW": "63"} if a[0] == "top" else {})))
    for screen in screens:
        W = screen[0]["canvas"][0] if "canvas" in screen[0] else 1920
        texts = [(d["text"], box(d)) for d in screen if d.get("kind") == 2]
        for i, (t, (x0, x1, y0, y1)) in enumerate(texts):
            assert x0 >= 0 and x1 <= W, (t, x0, x1, W)
            for u, (a0, a1, b0, b1) in texts[:i]:
                assert x1 <= a0 + 1 or a1 <= x0 + 1 or y1 <= b0 or b1 <= y0, (t, u)


@needs_gcc
def test_arabic_is_mirrored_and_so_are_its_keys(harness):
    en, ar = (items(harness, "layout", 1920, 1080, CC_LANG=x) for x in ("en", "ar"))
    for a, b in zip((x for x in en if "hit" in x), (x for x in ar if "hit" in x)):
        assert a["hit"] == b["hit"] and abs(1920 - a["x"] - a["w"] - b["x"]) < 0.1

    def last(keys, lang):
        return subprocess.run([str(harness), "keys", keys], capture_output=True, text=True, check=True,
                              env={**os.environ, "CC_LANG": lang}).stdout.splitlines()[-1].split(" ", 1)[1]
    assert last("right right", "en") == last("left left", "ar")
    assert last("up cross right", "en") == last("up cross left", "ar")  # louder, towards the side it fills to


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_symbols_are_the_menus_own(tmp_path):
    subprocess.run(["node", str(ROOT / "scripts" / "cc_symbols.mjs"), "made.h"], cwd=tmp_path, check=True)
    assert (tmp_path / "made.h").read_text(encoding="utf-8") == (ROOT / "engine" / "cc_symbols.h").read_text(encoding="utf-8"), \
        "run: node scripts/cc_symbols.mjs"


def test_every_symbol_used_is_there():
    spec = importlib.util.spec_from_file_location("cc_preview", ROOT / "tests" / "cc_preview.py")
    pytest.importorskip("PIL")
    preview = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preview)
    used = set(re.findall(r'icon = L"(\w+)"', LAYOUT)) | {"frames", "clock", "rate", "lost", "battery", "timer", "volume", "mute", "cross", "circle", "lr"}
    assert used <= set(preview.symbols())
    assert "MDL2" not in ENGINE


def test_the_screen_stays_on_and_the_clock_is_windows_own():
    thread = ENGINE[ENGINE.index("static DWORD WINAPI input_thread"):]
    assert "SetThreadExecutionState(ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED)" in thread[:900]
    assert "LOCALE_SSHORTTIME" in ENGINE
    assert ENGINE.count('L"%02d:%02d"') == 1  # cc_clock's


def test_psrelay_tells_the_engine_its_language():
    assert '"language": self.cfg.language' in (ROOT / "psrelay" / "core" / "runner.py").read_text(encoding="utf-8")
    assert '"language")) cc_set_lang(v)' in ENGINE
    note = re.search(r'CEILING_NOTE = \("(.*?)"\s*"(.*?)"\)', (ROOT / "psrelay" / "core" / "runner.py").read_text(encoding="utf-8"), re.S)
    assert note[1] + note[2] in {r[0] for r in ROWS}
