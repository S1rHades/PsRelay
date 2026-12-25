"""v1.59 menu changes (design review): checked against the app's sources, the
way tests/test_bughunt2.py checks the engine. The Control Center's own
behaviour is driven for real in tests/test_control_center.py."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
NAV = (WEB / "nav.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
CSS = (WEB / "style.css").read_text(encoding="utf-8")
AMB = (WEB / "ambient.js").read_text(encoding="utf-8")
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
CC = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")


def _handler(anchor, n=600):
    i = APP.index(anchor)
    return APP[i:i + n]


def test_circle_while_reconnecting_does_not_end_the_stream():
    i = APP.index('["rc-end"')
    block = APP[i:i + 1200]
    m = re.search(r"onBack: \(\) => ([^}]*)\}", block)
    assert m and "disconnect" not in m.group(1) and "toast" in m.group(1)
    assert '["circle", "End stream"]' not in APP


def test_destructive_actions_ask_first_with_cancel_focused():
    for anchor in ('$("#opt-remove", m)', '$("#ps-out", m)', 'clear.addEventListener("confirm"'):
        h = _handler(anchor, 400)
        assert "askConfirm(" in h, anchor
        assert h.index("askConfirm(") < h.index("api."), anchor  # asks before acting
    ask = _handler("function askConfirm(", 1200)
    # Only a question that puts nothing at risk (safe: true) starts on its own button.
    assert 'initial: safe ? "#cf-yes" : "#cf-no"' in ask and 'safe ? "primary" : "danger"' in ask
    app = _handler("async function saveReport()", 1200)
    assert app.count("safe: true") == 1 and (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8").count("safe: true") == 1
    assert 'id="modal-confirm"' in HTML
    assert "askConfirm(" in _handler("async function resetDefaults()", 300)


def test_one_vocabulary():
    assert "Hide glitches" not in APP and "Wi-Fi performance mode" not in APP
    assert 'label: "Recovery"' in APP and 'label: "Pause Wi-Fi scans"' in APP
    assert 'L"Overlay"' in CC and 'L"Stats"' not in CC


def test_volume_in_settings():
    assert re.search(r'key: "volume", label: "Volume".*min: 0, max: 100, step: 5', APP)
    assert 'kind: "header", label: "Sound" }' in APP


def test_control_center_help_is_true():
    assert "about a second" not in HTML and "(or <b>PS</b>)" not in HTML


def test_switch_pads_get_their_own_hints():
    assert "SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_PRO" in ENGINE and "Switch Pro Controller" in ENGINE
    assert "SDL_VERSION_ATLEAST(2, 24, 0)" in ENGINE


def test_l1_r1_and_settings_memory():
    h = _handler("function openSettings(", 2700)
    assert 'a === "l1" || a === "r1"' in h
    # v2.44: straight on the pages, back on the row left there; no page of tiles first.
    assert "lastRow = el._row.key" in h and "x._row.key === lastRow" in h and "tile-" not in h


def test_motion():
    assert "e * dist * 3" not in ENGINE and "SPI_GETCLIENTAREAANIMATION" in ENGINE
    assert "reduce-motion" in AMB and "draw(0)" in AMB
    assert "transform 260ms" in CSS
    assert "else nudge(cur, dir);" in NAV and "@keyframes nudge-down" in CSS
    assert ".row .help { font-size: var(--fs-2)" in CSS  # v1.92: 15 px, as a type token


def test_end_stream_question_waits_for_an_answer():
    assert "cc_end_armed_ms" not in ENGINE  # v2.36: a dialog with Keep playing in focus; it doesn't time out


def test_end_stream_arming_is_logged():
    for line in ("End stream: asking first", "End stream cancelled\\n"):
        assert line in ENGINE, line


def test_live_rtt_used_everywhere():
    assert ENGINE.count("live_rtt_ms()") >= 4
    assert "session.rtt_us / 1000.0 : 0," not in ENGINE.replace("rtt_start_ms", "")
    assert "video_late=%llu rtt_start_ms=%.1f" in ENGINE
