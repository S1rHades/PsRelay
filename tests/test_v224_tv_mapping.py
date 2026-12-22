"""v2.24: Button mapping on Android TV, and drawings for DualShock 4 and Xbox pads."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
KT = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki"


def read(p):
    return Path(p).read_text(encoding="utf-8")


def test_the_tv_answers_the_mapping_page_with_the_windows_calls():
    api = read(KT / "home" / "PsrApi.kt")
    for call, fn in (("controller_info", "mappingInfo"), ("find_button", "findButton"), ("assign_button", "assignButton"),
                     ("reset_mapping", "resetMapping"), ("cancel_remap", "cancelCapture")):
        assert re.search(r'"%s" -> [^\n]*home\.%s\(' % (call, fn), api), call
    home = read(KT / "home" / "HomeActivity.kt")
    # Rows in the Windows shape; PS and the touchpad are the TV's, and say so.
    for k in ('"key"', '"sends"', '"sends_label"', '"custom"', '"locked"', '"targets"', '"remap_found"'):
        assert k in home, k


def test_listening_only_on_the_home_screen_and_a_remote_still_moves_the_page():
    home = read(KT / "home" / "HomeActivity.kt")
    body = home[home.index("private fun captureKey"):home.index("private fun captureMotion")]
    assert "if(!fromPad(event.source))\n\t\t\treturn false" in body  # remote keys pass through (its Back leaves)
    assert "swallowUntil" in body  # the found button's release doesn't move the page
    stream = read(KT / "stream" / "StreamActivity.kt")
    assert "findButton" not in stream and "capturing" not in stream


def test_the_map_applies_after_the_key_table_in_the_stream():
    si = read(KT / "session" / "StreamInput.kt")
    assert "ButtonMap.apply(buttonMap, controllerState) or touchControllerState or assistControllerState" in si
    # One key table, shared with the mapping page, so the Cross/Circle swap setting applies first.
    assert "ButtonMap.buttonFor(keyCode, swapCrossMoon)" in si
    assert "preferences.buttonMap(key)" in si  # per controller (vendor:product)
    bm = read(KT / "session" / "ButtonMap.kt")
    assert 'TV_KEEPS = setOf("ps", "touchpad")' in bm


def test_the_mapping_row_shows_on_tv_in_a_controller_category():
    page = read(WEB / "app.js")
    assert re.search(r'\{ group: "action", key: "mapping"', page)  # not pc: true any more
    assert "$('[data-cat=\"controls\"]').remove()" not in page
    assert 'ctl.lastChild.textContent = "Controller"' in page


def test_locked_rows_cant_be_picked_and_targets_come_from_the_device():
    page = read(WEB / "app.js")
    assert 'if (el && !r.locked) el.addEventListener("confirm"' in page
    assert "MAP.info.targets ? MAP.info.targets.includes(k)" in page
    assert "No button sends ${mapLabel(row.sends)} then." in page


def test_dualshock_4_and_xbox_pads_get_a_drawing_with_every_button():
    js = read(WEB / "padfig.js")
    assert "const mapDraws = () => !!(MAP.info && PADFIG.has(MAP.info.family))" in read(WEB / "app.js")
    for fam in ("ps5", "ps4", "xbox"):
        assert re.search(r"^    %s: \{" % fam, js, re.M), fam
    xbox = js[js.index("    xbox: {"):]
    for k in ("cross", "circle", "square", "triangle", "up", "down", "left", "right", "l1", "r1", "l2", "r2", "l3", "r3", "share", "options", "ps"):
        assert f"{k}: [" in xbox or f'"{k}"' in xbox, k
    assert "<image" not in js and "<text" not in js  # drawn, no artwork and no font-dependent letters
