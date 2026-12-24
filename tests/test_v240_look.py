"""v2.40: Settings that say what you changed, undo, and the look and reading choices."""
import json
import re
from pathlib import Path

from psrelay.core.config import LOOKS, AppConfig

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
CSS = (WEB / "style.css").read_text(encoding="utf-8")
KT = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")


def test_looks_load_and_bad_values_fall_back(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"text_size": "largest", "glow": "neon", "density": "roomy", "high_contrast": "yes"}), encoding="utf-8")
    c = AppConfig.load(p)
    assert (c.text_size, c.glow, c.density, c.high_contrast) == ("largest", "soft", "roomy", False)


def test_the_defaults_are_the_first_of_each():
    c = AppConfig()
    assert all(getattr(c, k) == v[0] for k, v in LOOKS.items())


def test_android_takes_the_same_values():
    for k, vals in LOOKS.items():
        m = re.search(rf'"{k}" to setOf\(([^)]*)\)', KT)
        assert m and set(re.findall(r'"(\w+)"', m[1])) == set(vals), k


def test_every_look_has_its_style():
    for k in ("text_size", "glow", "density"):
        for v in LOOKS[k][1:]:
            assert f"body.{k.replace('_', '-')}-{v}" in CSS


def test_simple_always_keeps_the_way_back_to_full():
    simple = re.search(r"const SIMPLE = (\[[^]]*\])", APP)[1]
    assert "settings_view" in json.loads(simple)
