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
    assert 'L"Mbps, %d asked"' in CC
    assert 'L"none, last 30 s"' in CC and 'L"some, last 30 s"' in CC


def test_polish():
    assert "notesHtml(notes)" in APP  # release notes rendered, not raw Markdown
    assert "Not measured" in APP and 'class="mp-count"' in APP
    assert ".ring .db-word { font-size: var(--fs-4)" in CSS
    assert ".modal.sheet.show { box-shadow: 0 0 0 100vmax" in CSS
