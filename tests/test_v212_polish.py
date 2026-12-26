"""v2.12: Control Center words and the last polish from the 13 Dec menu review."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "psrelay" / "ui" / "web" / "style.css").read_text(encoding="utf-8")
APP = (ROOT / "psrelay" / "ui" / "web" / "app.js").read_text(encoding="utf-8")
CC = (ROOT / "engine" / "cc_layout.h").read_text(encoding="utf-8")

# Colours written outside the :root tokens. The count may only go down:
# lower this number when you move one into a token.
COLOUR_LITERALS_MAX = 1  # v2.13: the one left is the focused button's white (pinned by test_v210_focus)


def test_colour_literals_only_go_down():
    start = CSS.index(":root")
    body = CSS[:start] + CSS[CSS.index("}", start):]
    n = len(re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", body))
    assert n <= COLOUR_LITERALS_MAX, f"{n} colour literals outside :root (max {COLOUR_LITERALS_MAX}); use a token"


def test_control_center_words():
    assert "RIGHT NOW" not in CC and 'L"ADJUST"' not in CC
    assert 'L"No frames lost in the last minute"' in CC  # words, not only a colour


def test_polish():
    assert "GUIDE.bringsHtml(u.release.notes, u.release.version)" in APP  # release notes rendered, not raw Markdown
    assert "Not measured" in APP and 'class="mp-count"' in APP
