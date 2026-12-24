"""v2.5: the app icon (the S mark since v2.36), Settings > Appearance > App icon and the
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
    assert APP_ICONS[:3] == ("blueprint", "midnight", "paper") and len(APP_ICONS) == 8
    for f in APP_ICONS:
        for name in (f"logo-{f}.svg", f"psrelay-{f}.ico"):
            assert (WEB / name).is_file(), name
    assert (ROOT / "assets" / "psrelay.ico").is_file()


def test_ico_holds_the_small_sizes():
    import struct

    data = (ROOT / "assets" / "psrelay.ico").read_bytes()
    _, kind, n = struct.unpack_from("<HHH", data)
    assert kind == 1
    sizes = {(data[6 + 16 * i] or 256) for i in range(n)}  # ICONDIRENTRY width, 0 = 256
    for z in (16, 24, 32, 48, 256):
        assert z in sizes


def test_blueprint_is_the_default_and_bad_values_fall_back(tmp_path):
    assert AppConfig().app_icon == "blueprint"
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"app_icon": "neon"}), encoding="utf-8")
    assert AppConfig.load(p).app_icon == "blueprint"
    p.write_text(json.dumps({"app_icon": "paper"}), encoding="utf-8")
    assert AppConfig.load(p).app_icon == "paper"


def test_setting_row_and_live_swap():
    assert '"app_icon"' in APP and '["blueprint", "Night"], ["midnight", "Black"], ["paper", "Paper"]' in APP
    assert "img.mark" in THEMES and 'id="brand-mark"' in HTML


def test_draw_on_respects_reduce_motion_and_plays_before_streams():
    # v2.36: at the start the opening screen plays it; Reduce motion skips that screen.
    assert 'id="splash"' in HTML and 'src="logo-draw.svg"' in HTML
    assert 'S.cfg.reduce_motion) $("#splash").remove()' in APP
    # Only the switch counts: with a media query as well, Windows' animations off left that screen up for good.
    for f in ("logo-draw.svg", "style.css", "motion.js", "ambient.js", "pictures.js"):
        assert "prefers-reduced-motion" not in (WEB / f).read_text(encoding="utf-8"), f
    assert APP.count("prefers-reduced-motion") == 1


def test_android_saves_the_choice():
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert '"app_icon"' in kt


def test_window_icon_follows_display_scale():
    app_py = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    body = app_py[app_py.index("def set_window_icon("):]
    body = body[: body.index("\ndef ")]
    assert "GetSystemMetrics(49)" in body and "GetSystemMetrics(11)" in body
    assert "(0, 16), (1, 32)" not in body
