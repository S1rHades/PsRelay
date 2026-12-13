"""v2.3: the home screen's game row (core/library.py), opening a chosen game
after the picture is up (core/launch.py, engine PRESS/ASSIST), and the same
on Android TV (GameLibrary.kt, LaunchAssist.kt)."""

import json
import re
from pathlib import Path

from psrelay.core import library, launch, network
from psrelay.core.library import Library, LibraryError

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
ENGINE = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
KT = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki"

# The shape PSN's trophy list answered with on the user's account (11 Dec),
# with made-up games.
TITLES = {"trophyTitles": [
    {"npServiceName": "trophy2", "npCommunicationId": "NPWR1", "trophyTitleName": "Ember Coast", "trophyTitleIconUrl": "https://img.example/1.png",
     "trophyTitlePlatform": "PS5", "progress": 46, "earnedTrophies": {"bronze": 10, "silver": 3, "gold": 1, "platinum": 0},
     "hiddenFlag": False, "lastUpdatedDateTime": "2026-12-10T20:00:00Z"},
    {"npServiceName": "trophy", "npCommunicationId": "NPWR2", "trophyTitleName": "Neon Drift", "trophyTitleIconUrl": "https://img.example/2.png",
     "trophyTitlePlatform": "PS4", "progress": 18, "earnedTrophies": {"bronze": 2}, "hiddenFlag": False, "lastUpdatedDateTime": "2026-12-08T20:00:00Z"},
    {"npCommunicationId": "NPWR3", "trophyTitleName": "Old Handheld Game", "trophyTitlePlatform": "PSVITA", "progress": 5, "lastUpdatedDateTime": "2026-12-09T20:00:00Z"},
    {"npCommunicationId": "NPWR4", "trophyTitleName": "Hidden One", "trophyTitlePlatform": "PS5", "hiddenFlag": True, "lastUpdatedDateTime": "2026-12-11T20:00:00Z"},
    {"npCommunicationId": "NPWR5", "trophyTitleName": "Hollow Pines", "trophyTitlePlatform": "PS5,PS4", "progress": 81, "lastUpdatedDateTime": "2026-12-01T20:00:00Z"},
]}


def test_trophy_list_becomes_console_games_newest_first():
    g = library.parse_titles(TITLES)
    assert [x["name"] for x in g] == ["Ember Coast", "Neon Drift", "Hollow Pines"]  # no Vita, no hidden
    assert g[0]["platform"] == "PS5" and g[0]["progress"] == 46 and g[0]["earned"] == 14 and g[0]["svc"] == "trophy2"
    assert g[2]["platform"] == "PS5"  # cross-gen: the PS5 version


def _lib(tmp_path, fetch=None):
    calls = []

    def f(url, token):
        calls.append(url)
        if fetch:
            return fetch(url, token)
        return TITLES

    lib = Library(root=tmp_path, fetch=f, fetch_bytes=lambda url: b"\x89PNG....")
    return lib, calls


def test_refresh_caches_and_row_orders_pins_and_hides(tmp_path):
    lib, calls = _lib(tmp_path)
    lib.refresh("tok")
    assert "trophyTitles" in calls[0] and not lib.stale()
    row = lib.row("Living Room PS5", True)
    assert row["source"] == "psn" and [g["name"] for g in row["games"]] == ["Ember Coast", "Neon Drift", "Hollow Pines"]
    assert row["games"][0]["home_pos"] == 0 and row["games"][1]["home_pos"] == 1
    assert row["games"][0]["icon"].startswith("data:image/png;base64,")
    lib.pin("NPWR5")
    lib.hide("NPWR2")
    row = Library(root=tmp_path).row("Living Room PS5", True)  # saved on disk
    assert [g["name"] for g in row["games"]] == ["Hollow Pines", "Ember Coast"] and row["hidden"] == 1
    # Pinning doesn't move a game on the console, so its home position doesn't change.
    assert row["games"][0]["home_pos"] == 2


def test_psn_refusing_keeps_the_last_good_list(tmp_path):
    lib, _ = _lib(tmp_path)
    lib.refresh("tok")

    def refuse(url, token):
        raise LibraryError("PSN didn't let this sign-in read your game list.", scope=True)

    lib2, _ = _lib(tmp_path, refuse)
    lib2.data["updated"] = 0
    lib2.refresh("tok")
    row = lib2.row("X", True)
    assert len(row["games"]) == 3 and row["scope"] is True and "didn't let" in row["error"]


def test_without_psn_the_row_is_games_seen_running(tmp_path):
    lib, _ = _lib(tmp_path)
    assert lib.row("Living Room PS5", False)["source"] == "none"
    lib.note_running("Living Room PS5", "PPSA01234_00", "Ember Coast")
    lib.note_running("Bedroom PS5", "CUSA00001_00", "Neon Drift")
    row = lib.row("Living Room PS5", False)
    assert row["source"] == "seen" and [g["name"] for g in row["games"]] == ["Ember Coast"] and row["games"][0]["platform"] == "PS5"


def test_latest_trophy_by_earned_time():
    earned = {"trophies": [{"trophyId": 1, "earned": True, "earnedDateTime": "2026-12-01T00:00:00Z"},
                           {"trophyId": 2, "earned": True, "earnedDateTime": "2026-12-09T00:00:00Z"}, {"trophyId": 3, "earned": False}]}
    names = {"trophies": [{"trophyId": 1, "trophyName": "First"}, {"trophyId": 2, "trophyName": "Lighthouse Keeper"}]}
    assert library.latest_trophy(earned, names) == "Lighthouse Keeper"
    assert library.latest_trophy({"trophies": []}, names) == ""


def test_discovery_reply_names_the_running_game():
    reply = b"HTTP/1.1 200 Ok\nhost-id:ABC\nhost-type:PS5\nhost-name:PS5-123\nrunning-app-titleid:PPSA01234_00\nrunning-app-name:Ember Coast\n"
    d = network.parse_discovery_reply(reply, "192.168.1.20")
    assert d.awake and d.app_id == "PPSA01234_00" and d.app_name == "Ember Coast"
    rest = network.parse_discovery_reply(b"HTTP/1.1 620 Server Standby\nhost-name:PS5-123\nrunning-app-name:Stale\n", "192.168.1.20")
    assert not rest.awake and rest.app_name == ""


# ---- opening a game ---------------------------------------------------------------
def test_plan_presses_only_after_a_fresh_wake():
    g = {"name": "Ember Coast", "home_pos": 0}
    assert launch.make_plan(g, True, "", True).presses == ["CROSS"]
    p = launch.make_plan({"name": "Neon Drift", "home_pos": 3}, True, "", True)
    assert p.presses == ["RIGHT"] * 3 and "press cross" in p.note_after.lower()  # the user's choice: Cross by itself only for the first tile
    assert launch.make_plan(g, False, "", True).presses == []  # already on: focus unknown
    assert launch.make_plan(g, None, "", False).presses == []  # through PSN: unknown
    assert launch.make_plan({"name": "X", "home_pos": None}, True, "", True).presses == []
    assert "already running" in launch.make_plan(g, False, "EMBER COAST™", True).note_before
    other = launch.make_plan(g, False, "Neon Drift", True)
    assert other.presses == [] and "close it" in other.note_before  # never closes a running game


def test_assist_presses_then_confirms_and_stops_on_takeover():
    sent = []
    a = launch.LaunchAssist({"name": "Ember Coast", "home_pos": 0}, sent.append, probe=lambda: "Ember Coast", sleep=lambda s: None)
    a.woke, a.at_home = True, True
    a.run()
    assert sent[0] == "ASSIST 1" and "PRESS CROSS 120" in sent and sent[-1] == "ASSIST 0"
    assert not any("didn't open" in s for s in sent)

    sent2 = []
    b = launch.LaunchAssist({"name": "Neon Drift", "home_pos": 3}, sent2.append, sleep=lambda s: b.taken_over.set())
    b.woke = True
    b.run()
    assert not any(s.startswith("PRESS") for s in sent2) and sent2[-1] == "ASSIST 0"

    sent3 = []
    c = launch.LaunchAssist({"name": "Ember Coast", "home_pos": 0}, sent3.append, probe=lambda: "Neon Drift", sleep=lambda s: None)
    c.woke, c.at_home = True, True
    c.run()
    assert any("didn't open Ember Coast" in s for s in sent3)


def test_engine_presses_safe_buttons_and_reports_takeover():
    assert '"PRESS ", 6' in ENGINE and "ASSIST %d" in ENGINE and 'say("TAKEOVER")' in ENGINE
    names = ENGINE[ENGINE.index("static uint32_t button_by_name"):ENGINE.index("static void rebuild_pad_state")]
    assert "BUTTON_PS" not in names and "OPTIONS" not in names  # nothing pressed may leave a game or open a menu
    assert "pad_state.buttons = buttons | inject_now();" in ENGINE


def test_runner_wires_the_assist():
    src = (ROOT / "psrelay" / "core" / "runner.py").read_text(encoding="utf-8")
    assert "self.assist.on_first_frame()" in src and '"TAKEOVER"' in src and "self.assist.woke = lan is False" in src


# ---- the page ------------------------------------------------------------------------
def test_row_keeps_console_home_first_with_the_connect_id():
    assert 'class="g-tile g-home" data-focus id="btn-connect"' in APP and "Console home" in APP
    assert "ROW_MAX = 8" in APP and 'id="games-all"' in APP and "openAllGames" in APP
    assert 'id="game-bg"' in HTML and 'id="modal-game"' in HTML and 'id="modal-games"' in HTML
    assert "api.connect(index, game ?" in APP  # Play passes the game; Console home doesn't


def test_game_options_say_what_psrelay_cant_see():
    assert "can't see what's installed" in APP
    assert '["square", "Game Options"]' in APP


def test_game_art_is_a_sharp_panel_not_a_live_blur():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    block = css[css.index("v2.3: the game row"):]
    assert "backdrop-filter" not in block and "filter: blur" not in block
    assert "cv.width = ART_PX" in APP and "blur(" not in APP[APP.index("function gameBackdrop"):APP.index("function gameTile")]


# ---- Android TV ----------------------------------------------------------------------
def test_android_has_the_same_api_and_rules():
    api = (KT / "home" / "PsrApi.kt").read_text(encoding="utf-8")
    for name in ("games", "games_refresh", "game_detail", "game_pin", "game_hide", "games_unhide"):
        assert f'"{name}" ->' in api, name
    lib = (KT / "home" / "GameLibrary.kt").read_text(encoding="utf-8")
    assert "trophy/v1/users/me/trophyTitles" in lib and "ROW_GAMES = 8" in lib
    la = (KT / "stream" / "LaunchAssist.kt").read_text(encoding="utf-8")
    assert "if(woke != true)" in la and "BUTTON_CROSS" in la and "BUTTON_PS" not in la
    assert "assistWatch" in (KT / "session" / "StreamInput.kt").read_text(encoding="utf-8")
