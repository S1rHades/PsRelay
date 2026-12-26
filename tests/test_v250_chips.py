"""v2.50: the Month page's stacks of chips (streams.js)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "psrelay" / "ui" / "web"


def _chips(minutes, back=1):
    """The chips of last month (or `back` months ago) with these minutes played: {day: minutes}."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    js = """global.window = {}; global.LANG = { loc: () => "en" };
%s
const now = new Date(), list = Object.entries(%s).map(([d, m]) => ({ at: new Date(now.getFullYear(), now.getMonth() - %d, +d, 20), played_s: m * 60 }));
console.log(window.STREAMS({ esc: (x) => x, startedAt: (x) => x.at }).month(list, %d).chips);
""" % ((WEB / "streams.js").read_text(encoding="utf-8"), json.dumps(minutes), back, back)
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert out.returncode == 0, out.stderr
    html = out.stdout
    stacks = {int(k): len(re.findall('class="chip"', body)) for k, body in
              re.findall(r'<g data-stack="\d+-\d+-(\d+)"(.*?)(?=<g data-stack|</svg>)', html, re.S)}
    return html, stacks


def test_a_chip_is_a_quarter_hour_and_a_short_stream_still_counts():
    html, stacks = _chips({3: 95, 9: 2, 10: 48})
    assert "Each chip is 15 minutes." in html
    assert (stacks[3], stacks[9], stacks[10], stacks[11]) == (6, 1, 3, 0)
    assert len(stacks) >= 28  # every day has its well


def test_long_days_make_bigger_chips_not_taller_stacks():
    for longest, says in ((120, "15 minutes"), (200, "30 minutes"), (480, "1 hour"), (900, "2 hours")):
        html, stacks = _chips({5: longest, 6: 10})
        assert f"Each chip is {says}." in html
        assert 4 <= stacks[5] <= 8 and stacks[6] == 1
    words = (WEB / "words.js").read_text(encoding="utf-8")  # one line stands for every number
    assert all(f"Each chip is {says}.|" in words for says in ("15 minutes", "1 hour", "2 hours"))


def test_a_month_without_streams_shows_no_tray():
    assert _chips({})[0].strip() == ""


def test_days_to_come_have_no_well():
    from datetime import date
    assert max(_chips({1: 30}, back=0)[1]) == date.today().day


def test_the_parting_is_the_same_in_css_and_js():
    js, css = (WEB / "streams.js").read_text(encoding="utf-8"), (WEB / "style.css").read_text(encoding="utf-8")
    rise, gap = re.search(r"RISE = ([\d.]+), GAP = ([\d.]+)", js).groups()
    assert f"calc(var(--k) * (-{rise}px - {gap}px * var(--p, 0)))" in css
    assert "height: calc(38vh / var(--z))" in css  # the page is zoomed on big screens; without this it covers the day's list
