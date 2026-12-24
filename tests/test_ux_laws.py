"""v1.88: the UX-laws pass (docs/ux-laws.md), checked against the app's sources
the way tests/test_menus_v159.py checks the v1.59 menus."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
CSS = (WEB / "style.css").read_text(encoding="utf-8")


def _rows(name):
    i = APP.index(f"const {name} = [")
    return APP[i:APP.index("\n  ];", i)]


def test_rule_is_written_down():
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    laws = (ROOT / "docs" / "ux-laws.md").read_text(encoding="utf-8")
    assert "docs/ux-laws.md" in claude
    assert len(re.findall(r"^\| \d+ \|", laws, re.M)) == 46  # v1.92: the full field guide


def test_quality_preset_leads_and_tuning_is_one_step_down():
    rows = _rows("PIC_ROWS")
    keys = re.findall(r'key: "(\w+)"', rows)
    assert keys[0] == "preset"
    tune = keys.index("tune")
    # Before More picture settings: a short list (Miller / Hick); everything after it is folded.
    assert len(set(keys[:tune])) <= 7
    for line in rows.splitlines()[rows.splitlines().index(next(l for l in rows.splitlines() if 'key: "tune"' in l)) + 1:]:
        if "key:" in line:
            assert 'adv: "tune"' in line, line
    # Presets never change frame rate, codec or Lowest lag (the user's own choices).
    i = APP.index("function presetValues(")
    body = APP[i:APP.index("\n  }", i)]
    for k in ("fps", "codec", "present"):
        assert k not in body


def test_one_resolution_row_and_switches_list_off_first():
    assert APP.count('key: "resolution"') == 1
    for m in re.finditer(r"options: \[\[(true|false), \"(\w+)\"\], \[(true|false), \"(\w+)\"\]\]", APP):
        assert m.group(1) == "false", m.group(0)


def test_sound_and_controller_rows_live_in_controller_and_sound():
    st, ctrl = _rows("PIC_ROWS") + _rows("SMOOTH_ROWS"), _rows("CTRL_ROWS")
    for k in ("volume", "mic", "mic_start", "dualsense", "motion"):
        assert f'key: "{k}"' in ctrl and f'key: "{k}"' not in st, k
    assert 'data-cat="controls"' in HTML and "Controller and sound" in HTML


def test_leftovers_only_when_needed():
    assert re.search(r'key: "update_access".*when: \(\) => !!\(S\.update\.has_token \|\| S\.update\.status === "error"\)', APP)
    assert re.search(r'key: "chiaki_path".*when: \(\) => !S\.chiakiBundled', APP)
    for k in ("mtu", "stall_timeout_s", "handshake_timeout_s"):
        assert re.search(r'key: "%s".*adv: "netadv" \}' % k, APP), k


def test_icons_are_drawn_not_characters():
    nav = HTML[HTML.index('id="set-nav"'):HTML.index("</nav>")]
    sym = (ROOT / "psrelay" / "ui" / "web" / "symbols.js").read_text(encoding="utf-8")  # drawn in by app.js
    assert nav.count('class="set-ico"') == 5 and "SYM(c.dataset.cat)" in APP
    assert all(f"    {k}: [" in sym for k in ("picture", "smooth", "controls", "look", "system"))
    for ch in "▶≋✚▣✦⚙":
        assert ch not in nav
    assert '<div class="pcard-art big">⌨</div>' not in APP


def test_help_is_one_line_until_focused():
    assert ".row:not(.focused) .help { display: -webkit-box; -webkit-line-clamp: 1;" in CSS


def test_nothing_pops_over_full_pages():
    i = APP.index("function notify(")
    assert "fullPageUp()" in APP[i:i + 400]
    # v1.97: any dialog, not only full pages, holds a notice back.
    i = APP.index("function openModal(")
    assert "holdNotify();" in APP[i:i + 300]
    assert 'const fullPageUp = () => !!document.querySelector(".modal.show, #pair.show");' in APP


def test_home_status_first_hint_and_last_stream():
    i = APP.index("function paintStatuses(")
    pill = APP[i:APP.index("function renderWelcome(", i)]
    assert "consoleStatus(c)" in pill and "esc(c.host)" not in pill
    assert 'id="ps5-pill"' in HTML and 'id="hero-last"' in HTML
    # The Control Center hint comes first while connecting, then others in turn (v2.40).
    assert '$("#conn-tip").innerHTML = waitTip()' in APP and "tips = [ccTip()]" in APP
    py = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    assert '"last_session": self._last_session()' in py


def test_pairing_tracker_follows_the_path():
    i = APP.index("function pairSteps()")
    body = APP[i:APP.index("\n  }", i)]
    assert "P.viaPsn" in body and "P.codePath" in body
    assert "Use a link code instead" in APP


def test_summary_leads_with_the_verdict_and_hides_the_rest_behind_square():
    i = APP.index("function showDebrief(")
    body = APP[i:APP.index("function openBackgrounds(", i)]
    assert "all = false" in body and '"Every number"' in body and 'initial: "#db-done"' in body
    assert body.index('id="db-done"') < body.index('id="db-again"')   # a stray Cross never starts a stream


def test_first_launch_is_step_one_of_setup():
    i = APP.index("function askLogsConsent(")
    body = APP[i:APP.index("function openOptions(", i)]
    assert 'class="cbox safe"' in body
    assert "function renderWelcome()" in APP and 'id="welcome"' in HTML  # adding a PS5 comes first, logs after a stream


def test_tv_stream_menu_matches_windows():
    kt = ROOT / "android" / "app" / "src" / "main"
    menu = (kt / "java" / "com" / "metallic" / "chiaki" / "stream" / "StreamMenu.kt").read_text(encoding="utf-8")
    strings = (kt / "res" / "values" / "strings.xml").read_text(encoding="utf-8")
    assert "R.layout.item_stream_menu" in menu and "R.drawable.psr_menu_power" in menu
    assert '<string name="psrelay_stream_menu_back_to_game">Resume</string>' in strings
    assert (kt / "res" / "layout" / "item_stream_menu.xml").exists()


def test_menu_sounds_are_optional_and_off_by_default():
    from psrelay.core.config import AppConfig
    assert AppConfig().menu_sounds is False
    app = (WEB / "app.js").read_text(encoding="utf-8")
    nav = (WEB / "nav.js").read_text(encoding="utf-8")
    assert 'key: "menu_sounds"' in app and '[[false, "Off"], [true, "On"]]' in app
    assert 'classList.contains("streaming")' in nav.split("function click")[1].split("function centre")[0]
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert '"menu_sounds"' in kt


def test_wake_and_connect_on_start_is_optional_with_a_countdown():
    from psrelay.core.config import AppConfig
    assert AppConfig().on_start == "home"
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert 'key: "on_start"' in app and '[["home", "Stay on home"], ["connect", "Connect"]]' in app
    auto = app.split("function autoConnect()")[1].split("\n  }\n")[0]
    assert "left = 5" in auto and 'onBack: () => done(false)' in auto  # Circle stays on Home
    assert "available" in auto  # never over an update
    assert "if (!S.connecting) askLanSearch(false)" in app
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert '"on_start"' in kt


def test_tv_signs_in_with_a_phone_and_keeps_the_tv_page():
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "api.psn_phone_start" in app and "Sign in on this TV instead" in app
    # every sign-in button goes through the one helper
    assert app.count("await api.psn_sign_in()") == 0 and app.count("await signInPsn()") == 3
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/psn/PhoneSignIn.kt").read_text(encoding="utf-8")
    assert "isSiteLocalAddress" in kt and "SecureRandom" in kt and "15 * 60_000" in kt
    assert "PsnAuth.accountFromCode(code, duid)" in kt and "PsnStore.save" in kt
    api = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert '"psn_phone_start"' in api and '"psn_phone_state"' in api and '"psn_phone_stop"' in api
    assert "com.google.zxing:core" in (ROOT / "android/app/build.gradle").read_text(encoding="utf-8")
