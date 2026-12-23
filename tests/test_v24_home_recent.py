"""v2.4: Recent streams show under the game row again, Down from the row
reaches them, and a PSN console's card follows the PSN sign-in state."""

from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
NAV = (WEB / "nav.js").read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n  }\n", i)]


def test_down_from_the_row_leaves_the_row():
    # The focused game tile is bigger, so geometry alone picked Console home.
    assert 'cur.closest("[data-scroll-row]")' in NAV
    assert "row.contains(el)" in NAV


def test_card_status_repaints_when_psn_state_arrives():
    assert "renderConsoles();" in APP[APP.index("api.psn_state()"):APP.index("api.psn_state()") + 200]
    psn_event = APP[APP.index('case "psn":'):APP.index('case "psn":') + 400]
    assert "paintStatuses();" in psn_event
    assert "paintStatuses();" in APP[APP.index("api.psn_sign_out()"):APP.index("api.psn_sign_out()") + 200]


def test_top_bar_only_says_via_psn_when_signed_in():
    assert 'S.psn.signed_in ? ["away", "Via PSN"] : ["", "Sign in to PSN"]' in APP
