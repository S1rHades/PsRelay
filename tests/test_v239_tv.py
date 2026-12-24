"""v2.39 on Android TV: the overlay and notices, the sleep timer, the PS5 cards
on the TV's own home screen, and the remote's prompts."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "android" / "app" / "src" / "main"
KT = MAIN / "java" / "com" / "metallic" / "chiaki"
WEB = ROOT / "psrelay" / "ui" / "web"


def read(p):
    return p.read_text(encoding="utf-8")


ACT = read(KT / "stream" / "StreamActivity.kt")
HOME = read(KT / "home" / "HomeActivity.kt")
API = read(KT / "home" / "PsrApi.kt")
CARDS = read(KT / "home" / "HomeCards.kt")
STRINGS = read(MAIN / "res" / "values" / "strings.xml")


def test_nothing_over_the_picture_is_drawn_between_ticks():
    hud = read(KT / "stream" / "StreamHud.kt")
    assert "onDraw" not in hud and "invalidate" not in hud
    tick = ACT[ACT.index("private val recoveryTick"):ACT.index("private fun paintHud()")]
    assert "paintHud()" in tick and "RECOVERY_TICK_MS = 5000L" in ACT
    layout = read(MAIN / "res" / "layout" / "view_stream_hud.xml")
    assert layout.count('android:visibility="gone"') == 4  # edge, numbers, words, card


def test_the_hud_uses_windows_words():
    cc = read(ROOT / "engine" / "cc_layout.h")
    for w in ("The connection is weak", "Steady again", "Battery low", "Battery almost empty", "Your PS5 is hiding this",
              "Still playing?", "End the stream?", "Keep playing", "End and rest", "Sleep timer", "Overlay"):
        assert ">%s</string>" % w in STRINGS and w in cc, w


def test_sleep_timer_asks_and_a_new_stream_starts_without_one():
    assert "sleepAt - SLEEP_ASKS_MS" in ACT and "askEnd(true)" in ACT
    assert "StreamActivity.setSleep(0)" in API[API.index("private fun connect("):API.index("private fun runConnect(")]
    pause = ACT[ACT.index("override fun onPause()"):ACT.index("private var recovery")]
    assert "removeCallbacks(sleepAsks)" in pause


def test_a_card_on_the_tv_home_screen_connects_its_own_ps5():
    assert "WRITE_EPG_DATA" in read(MAIN / "AndroidManifest.xml")
    assert "FEATURE_LEANBACK" in CARDS and "TYPE_PREVIEW" in CARDS
    assert "indexOf(key)" in CARDS  # by the PS5, not its place in the list
    assert "HomeCards.want(intent)" in HOME and "LogUpload.streams == 0" in HOME
    assert '"wanted_ps5" ->' in API
    app = read(WEB / "app.js")
    assert 'case "wanted_ps5": playWanted()' in app and "await playWanted()" in app


def test_the_remote_has_its_own_prompts():
    glyphs, app, nav = read(WEB / "glyphs.js"), read(WEB / "app.js"), read(WEB / "nav.js")
    assert re.search(r'remote: \{ cross: key\("OK"\), circle: key\("Back"\), square: key\("Hold OK"\)', glyphs)
    assert 'tv ? "remote" : "keyboard"' in app and "!info.connected && !tv" in app
    assert 'GLYPH[g] !== ""' in nav
    assert "private fun remoteOk(" in HOME and 'nav("square")' in HOME
    assert 'REMOTE("OK", "Back", "Back")' in read(KT / "stream" / "StreamMenu.kt")
