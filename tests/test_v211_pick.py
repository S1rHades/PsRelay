"""v2.11: Cross enters a Settings row with more than two choices."""
from pathlib import Path

APP = (Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web" / "app.js").read_text(encoding="utf-8")


def test_cross_enters_rows_with_choices_and_circle_cancels():
    assert 'const picks = (row) => row.kind === "range" || row.kind === "swatch" || (row.kind === "seg" && row.options.length > 2);' in APP
    assert "if (endPick(true)) return; // Circle while choosing" in APP
    assert '[["dpad", "Choose"], ["cross", "Done"], ["circle", "Cancel"]]' in APP
    assert 'const back = cancel && getVal(p.row) !== p.orig;\n    if (back) setVal(p.row, p.orig);' in APP
