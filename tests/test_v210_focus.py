"""v2.10: one focus, fewer generated-UI tells (13 Dec menu review, phase 2a)."""
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"
CSS = (WEB / "style.css").read_text(encoding="utf-8")
APP = (WEB / "app.js").read_text(encoding="utf-8")


def test_only_focus_glows():
    # v2.36 (the user's choice): focus is a lit ring and fill in the chosen
    # colour; a chosen option gets a thin line and no glow, so they differ.
    ring = CSS.split("[data-focus]::before {")[1].split("}")[0]
    assert "var(--focus-ring)" in ring and "var(--glow)" in ring
    assert "background: var(--focus-fill)" in CSS.split(".btn.focused {")[1].split("}")[0]
    for rule in (".btn.primary {", ".seg span.on, .chip.on, .pill.sel {", ".seg.cards > span.on {"):
        assert "--glow" not in CSS.split(rule)[1].split("}")[0], rule


def test_no_tracked_capitals_or_dashed_edges():
    assert "text-transform: uppercase" not in CSS and "text-transform:uppercase" not in APP
    dashed = [ln for ln in CSS.splitlines() if "dashed" in ln]
    assert all(".k-aim" in ln or "the relay link" in ln for ln in dashed), dashed  # only the PS5-aim line and (v2.13) the relay link


def test_remove_is_last_and_icons_are_drawn():
    i = APP.index("function openOptions(")
    menu = APP[i:APP.index("openModal(", i)]
    assert menu.rindex('class="btn') < menu.index('id="opt-remove"') and "Cancel" not in menu  # v2.49: Circle leaves
    assert "\\u2699" not in APP
