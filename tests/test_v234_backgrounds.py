"""v2.34: the background lineup and the colours."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from psrelay.core.config import ACCENTS, BACKGROUNDS, RETIRED_ACCENTS, AppConfig

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"
THEMES = (WEB / "themes.js").read_text(encoding="utf-8")
AMBIENT = (WEB / "ambient.js").read_text(encoding="utf-8")


def _lum(rgb):
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return sum(w * f(v / 255) for w, v in zip((0.2126, 0.7152, 0.0722), rgb))


def _hex(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def test_page_and_config_offer_the_same_choices():
    assert tuple(re.findall(r'^    (\w+): +\{ name: "\w+", +accent:', THEMES, re.M)) == ACCENTS
    block = THEMES[THEMES.index("const BACKGROUNDS"):THEMES.index("};", THEMES.index("const BACKGROUNDS"))]
    assert tuple(re.findall(r"^    (\w+): ", block, re.M)) == BACKGROUNDS
    scenes = re.search(r"const SCENES = \{(.*?)\}", AMBIENT).group(1)
    assert {s.split(":")[0].strip() for s in scenes.split(",")} == set(BACKGROUNDS) - {"black"}


def test_white_text_is_readable_on_every_colour():
    for accent in re.findall(r'accent: "(#\w{6})"', THEMES):
        assert 1.05 / (_lum(_hex(accent)) + 0.05) >= 4.5, accent


def test_retired_choices_move_and_a_still_background_stays_still():
    assert set(RETIRED_ACCENTS.values()) <= set(ACCENTS)
    for old, new in RETIRED_ACCENTS.items():
        assert AppConfig._from_raw({"accent": old}).accent == new
    for old in ("midnight", "ocean", "carbon", "aurora"):
        assert AppConfig._from_raw({"background": old}).background == "black"
    assert AppConfig._from_raw({}).background == "animated"
    assert AppConfig._from_raw({"background": "animated"}).background == "animated"  # Waves keeps its saved name


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_moves_retired_choices_the_same_way():
    # Android saves what the page sends, so there the page has to do this itself.
    js = "globalThis.window = globalThis; globalThis.document = {};" + THEMES + """
      ;console.log(JSON.stringify({ a: Object.fromEntries(%s.map((k) => [k, THEME.accentOf({ accent: k })])),
        b: ["midnight", "ocean", "carbon", undefined, "glow"].map((k) => THEME.backgroundOf({ background: k })) }))""" % json.dumps([*RETIRED_ACCENTS, *ACCENTS])
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out["a"] == {**RETIRED_ACCENTS, **{k: k for k in ACCENTS}}
    assert out["b"] == ["black", "black", "black", "animated", "glow"]


@pytest.mark.parametrize("scene, lights", [("chip", ("tracks", "core", "lid")), ("joystick", ("ring", "dots", "lid")), ("coil", ("mid", "turns"))])
def test_a_rendered_background_has_a_picture_and_its_lights_for_every_colour(scene, lights):
    for accent in ACCENTS:
        pic = (WEB / f"{scene}-{accent}.webp").read_bytes()
        assert pic[8:12] == b"WEBP" and len(pic) < 250_000, accent
    data = json.loads((WEB / f"{scene}.js").read_text(encoding="utf-8").split(f"window.{scene.upper()} = ")[1].rstrip().rstrip(";"))
    assert all(data[k] for k in lights)
    page = (WEB / "index.html").read_text(encoding="utf-8")
    assert page.index(f"{scene}.js") < page.index("ambient.js")
