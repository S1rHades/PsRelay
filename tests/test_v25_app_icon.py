"""v2.5: the relay-switch icon, Settings > Appearance > App icon and the
Draw-on animation."""

import json
from pathlib import Path

from psrelay.core.config import APP_ICONS, AppConfig

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
THEMES = (WEB / "themes.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")


def test_every_finish_has_its_files():
    assert APP_ICONS == ("blueprint", "midnight", "paper")
    for f in APP_ICONS:
        for name in (f"logo-{f}.svg", f"logo-{f}-draw.svg", f"psrelay-{f}.ico"):
            assert (WEB / name).is_file(), name
    assert (ROOT / "assets" / "psrelay.ico").is_file()


def test_ico_holds_the_small_sizes():
    from PIL import Image

    sizes = Image.open(ROOT / "assets" / "psrelay.ico").info["sizes"]
    for z in (16, 24, 32, 48, 256):
        assert (z, z) in sizes


def test_blueprint_is_the_default_and_bad_values_fall_back(tmp_path):
    assert AppConfig().app_icon == "blueprint"
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"app_icon": "neon"}), encoding="utf-8")
    assert AppConfig.load(p).app_icon == "blueprint"
    p.write_text(json.dumps({"app_icon": "paper"}), encoding="utf-8")
    assert AppConfig.load(p).app_icon == "paper"


def test_setting_row_and_live_swap():
    assert '"app_icon"' in APP and '["blueprint", "Blueprint"]' in APP
    assert 'pick(["accent", "background", "app_icon"' in APP
    assert "img.mark" in THEMES and 'id="brand-mark"' in HTML and 'id="conn-mark"' in HTML


def test_draw_on_respects_reduce_motion_and_plays_before_streams():
    body = THEMES[THEMES.index("function drawOn("):]
    assert "reduce-motion" in body[:400] and "prefers-reduced-motion" in body[:400]
    assert 'THEME.drawOn($("#conn-mark"))' in APP
    for f in APP_ICONS:
        svg = (WEB / f"logo-{f}-draw.svg").read_text(encoding="utf-8")
        assert "prefers-reduced-motion" in svg


def test_android_saves_the_choice():
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert '"app_icon"' in kt
