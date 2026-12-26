"""v1.92: the full field-guide pass (docs/ux-laws.md, "26 more laws" and
"Chapter checks"), checked where a machine can check it."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
NAV = (WEB / "nav.js").read_text(encoding="utf-8")
CSS = (WEB / "style.css").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
CC = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")
KT = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki"


def _token(name):
    return re.search(r"--%s:\s*([^;]+);" % re.escape(name), CSS).group(1).strip()


def test_text_uses_six_sizes_and_nothing_under_13px():
    sizes = {int(_token(f"fs-{i}").rstrip("px")) for i in range(1, 7)}
    assert len(sizes) == 6 and min(sizes) >= 13
    # Every other font size in the app's own stylesheet and markup is a token
    # (two icon glyphs excepted), so no stray small size creeps back in.
    for src in (CSS, APP):
        for m in re.finditer(r"font-size:\s*([0-9.]+)px", src):
            line = src[src.rfind("\n", 0, m.start()) + 1:src.find("\n", m.end())]
            assert "an icon, not text" in line, line


def test_spacing_steps_of_four():
    for m in re.finditer(r"(?:^|[;{\s])(?:padding|margin|gap)[a-z-]*:\s*([^;}]+)", CSS):
        for v in re.findall(r"(?<![\w.-])(\d+(?:\.\d+)?)px", m.group(1)):
            assert float(v) <= 2 or float(v) % 4 == 0, m.group(0)


def test_control_center_colours_are_the_web_tokens():
    def cc(name):
        return re.search(r"#define %s 0x([0-9A-Fa-f]{6})" % name, CC).group(1).lower()
    assert cc("CC_ON") == "1670d6" == _token("accent").lstrip("#").lower()
    assert cc("CC_LIT") == _token("lit").lstrip("#").lower()
    assert cc("CC_LIT_GLOW") == _token("lit-glow").lstrip("#").lower()
    assert cc("CC_END_EDGE") == _token("bad").lstrip("#").lower()
    assert cc("CC_WARN") == _token("warn").lstrip("#").lower()
    assert cc("CC_ACCENT") == _token("accent-2").lstrip("#").lower()
    assert "CC_GREEN" not in CC  # one "on" colour
    assert cc("CC_GOOD") == _token("good").lstrip("#").lower()


def test_android_colours_are_the_web_tokens():
    # v2.13: one token set for all three renderers.
    xml = (ROOT / "android" / "app" / "src" / "main" / "res" / "values" / "colors.xml").read_text(encoding="utf-8")
    pairs = {"psr_ink_0": "ink-0", "psr_ink_1": "ink-1", "psr_ink_2": "ink-2", "psr_ink_3": "ink-3",
             "psr_ink_4": "ink-4", "psr_tx_1": "tx-1", "psr_tx_2": "tx-2", "psr_tx_3": "tx-3",
             "psr_blue": "accent", "psr_blue_2": "accent-2", "psr_lit": "lit", "psr_contact": "contact",
             "psr_good": "good", "psr_warn": "warn", "psr_bad": "bad"}
    for name, tok in pairs.items():
        v = re.search(r'<color name="%s">(#[0-9a-fA-F]{6})</color>' % name, xml).group(1).lower()
        assert v == _token(tok).lower(), (name, v, _token(tok))
    kt = (KT / "stream" / "StreamMenuStats.kt").read_text(encoding="utf-8") if (KT / "stream" / "StreamMenuStats.kt").exists() else ""
    for const, tok in (("GOOD", "good"), ("WARN", "warn"), ("BAD", "bad"), ("BLUE", "accent-2"), ("TEXT1", "tx-1"), ("TEXT2", "tx-2")):
        if kt:
            assert "const val %s = 0xFF%s" % (const, _token(tok).lstrip("#").upper()) in kt, const


def test_control_center_toggles_say_their_state_in_words():
    assert "cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 41, CC_STATE" in CC
    assert "#define CC_CAPTION 24" in CC
    for st in ('L"Off", L"Top", L"Side"', 'L"Off", L"On", L"Strong"', 'L"Muted", L"On"'):
        assert st in CC


def test_focus_has_a_role_name_and_value_for_screen_readers():
    i = NAV.index("function setFocus(")
    assert "aria(el)" in NAV[i:i + 900] and "el.focus({ preventScroll: true })" in NAV[i:i + 1100]
    a = NAV[NAV.index("function aria("):NAV.index("function pressed(")]
    assert '"slider"' in a and '"button"' in a and "aria-valuetext" in a and "aria-label" in a
    assert 'role="status"' in HTML or 'aria-live' in HTML


def test_press_and_reduce_motion():
    assert "pressed(layer.focused)" in NAV and "[data-focus].pressed" in CSS
    assert 'key: "reduce_motion"' in APP and "body.reduce-motion *" in CSS
    from psrelay.core.config import AppConfig
    assert AppConfig().reduce_motion is None  # the first start takes the system's choice


def test_logs_are_a_real_choice():
    i = APP.index("function askLogsConsent(")
    body = APP[i:APP.index("function openOptions(", i)]
    assert "Share stream logs" in body and "Don't share" in body and "works the same either way" in body
    assert body.count('class="btn equal"') == 2 and "btn primary" not in body
    assert "Quit PSRelay" not in body and "answer(false)" in body
    assert 'key: "logs_consent"' in APP  # Settings > PSRelay
    py = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    assert "cfg.logs_answered = True" in py and "logupload.clear_queue()" in py
    assert "if (!logsAnswered() && api.set_logs_consent) askLogsConsent();" in APP  # after the first stream
    kt = (KT / "home" / "PsrApi.kt").read_text(encoding="utf-8")
    assert '"logs_answered"' in kt and "LogUpload.clearQueue" in kt


def test_logs_consent_keeps_earlier_answers(tmp_path):
    import json
    from psrelay.core.config import AppConfig
    cfg = AppConfig._from_raw(json.loads('{"logs_consent": true}'))
    assert cfg.logs_answered and cfg.logs_consent
    cfg = AppConfig._from_raw(json.loads('{"logs_answered": true}'))
    assert cfg.logs_answered and not cfg.logs_consent


def test_clear_queue(tmp_path):
    from psrelay.core import logupload
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt.gz").write_text("y")
    assert logupload.clear_queue(tmp_path) == 2 and not any(tmp_path.iterdir())


def test_presets_keep_the_custom_mix():
    from psrelay.core.config import AppConfig, clean_mix
    assert clean_mix({"bitrate_mbps": 35, "upscale": "fsr", "fps": 30, "x": [1]}) == {"bitrate_mbps": 35, "upscale": "fsr"}
    assert AppConfig._from_raw({"custom_mix": {"resolution": 1080}}).custom_mix == {"resolution": 1080}
    i = APP.index("function setVal(")
    body = APP[i:APP.index("\n  }", i)]
    assert "custom_mix" in body and "hasMix()" in body


def test_connect_estimate():
    from psrelay.core import report
    t = report.connect_times([{"console": "A", "connect_s": 6.1}, {"console": "A", "connect_s": 12}, {"console": "A", "connect_s": 5}])
    assert t == {"A": {"home": 6}}
    assert "usually about ${usual} s" in APP


def test_help_is_a_complete_sentence_until_focused():
    assert "firstSentence(help)" in APP and ".row.focused .help .hf" in CSS
    for m in re.finditer(r'short: "([^"]+)"', APP):
        assert len(m.group(1)) <= 80 and m.group(1).endswith("."), m.group(1)


def test_tv_safe_area_and_scale():
    assert "body.androidtv { --z: 1.5; --fs-1: 16px; --fs-2: 16px; }" in CSS  # v2.13: 24 px floor on a 1080p TV
    assert "--safe-x: 69px; --safe-y: 39px;" in CSS


def test_changes_confirmed_near_focus():
    i = APP.index("function toast(")
    assert "getBoundingClientRect" in APP[i:i + 1200]
    assert 'class="btn done-note"' in APP or 'ok.className = "btn done-note"' in APP
