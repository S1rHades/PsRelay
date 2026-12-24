"""v2.40: the menus in French, German and Arabic (words.js, lang.js)."""
import re
from pathlib import Path

from psrelay.core.config import AppConfig

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "psrelay" / "ui" / "web"
NUM = re.compile(r"(?<![A-Za-uw-z])\d+(?:[.,:]\d+)*")  # the same as lang.js


def read(name):
    return (WEB / name).read_text(encoding="utf-8")


def lines():
    body = read("words.js").split("`")[1].strip()
    return [line.split("|") for line in body.split("\n")]


def test_every_phrase_has_all_four_languages():
    for cells in lines():
        assert len(cells) == 4 and all(c.strip() for c in cells), cells


def test_no_phrase_is_listed_twice():
    keys = [NUM.sub("#", c[0]) for c in lines()]
    assert not {k for k in keys if keys.count(k) > 1}


def test_translations_keep_the_numbers_and_the_blanks():
    for en, *others in lines():
        blanks = len(re.findall(r"\{\d?\}", en))
        for other in others:
            # A blank may be left out ("this PC" as "this device"), never made up.
            used = re.findall(r"\{(\d?)\}", other)
            assert len(used) <= blanks and all(int(n or 1) <= blanks for n in used), (en, other)
            assert set(NUM.findall(re.sub(r"\{\d\}", "", other))) <= set(NUM.findall(en)), (en, other)


def test_every_setting_is_translated():
    app, known = read("app.js"), {NUM.sub("#", c[0]) for c in lines()}
    rows = re.findall(r'\{ [^{}]*?key: "\w+", label: "([^"]+)"(?:, help: "([^"]+)")?', app)
    assert len(rows) > 40
    same = {"HDR", "Volume", "PSRelay"}
    missing = [t for row in rows for t in row if t and t not in same and NUM.sub("#", t) not in known]
    assert not missing


def test_english_is_the_default_and_does_nothing():
    assert AppConfig().language == "en"
    lang = read("lang.js")
    # English returns before the page is watched.
    assert lang.index('if (code === "en") return;') < lang.index("eye.observe(")


def test_the_choice_is_kept_on_both_platforms():
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert '"language"' in kt
    assert 'key: "language"' in read("app.js")
