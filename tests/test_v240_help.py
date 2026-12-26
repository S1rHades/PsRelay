"""v2.40: setting up, help and updates (guides.js)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "psrelay" / "ui" / "web"
GUIDES = (WEB / "guides.js").read_text(encoding="utf-8")
APP = (WEB / "app.js").read_text(encoding="utf-8")


def _js(expr):
    """Runs guides.js with stand-ins and prints one expression as JSON."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    head = "global.window = {}; global.localStorage = { getItem: () => null, setItem() {} };\n"
    tail = "\nconst G = window.GUIDES({ $: () => null, esc: (x) => x, S: { cfg: {} }, U: 0 });\nconsole.log(JSON.stringify(" + expr + "));"
    out = subprocess.run([node, "-e", head + GUIDES + tail], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_update_notes_become_short_lines():
    notes = "**The menus**\\n\\n- **Wi-Fi strength** beside the clock.\\n- **Fixed:** the steps showed each number twice.\\n- Checked in the built-in demo."
    html = _js(f'G.bringsHtml("{notes}", "2.49")')
    assert "<h3>New in v2.49</h3><ul><li>Wi-Fi strength" in html
    assert "<h3>Fixed</h3><ul><li>The steps showed each number twice" in html
    assert "demo" not in html


def test_help_points_at_settings_that_exist():
    import re

    keys = re.findall(r'go\("(\w+)", "(\w+)"', GUIDES)
    assert len(keys) >= 7
    smooth, pic = APP.split("const SMOOTH_ROWS")[1].split("];\n")[0], APP.split("const PIC_ROWS")[1].split("];\n")[0]
    for cat, key in keys:
        assert f'key: "{key}"' in {"picture": pic, "smooth": smooth}[cat], key


def test_wifi_page_never_promises_a_quality_the_link_cannot_hold():
    body = GUIDES[GUIDES.index("  function carries(l)"):GUIDES.index("  function openWifi")]
    node = shutil.which("node")
    if not node:
        pytest.skip("no node")
    tries = [(90, 866, "5 GHz"), (90, 100, "5 GHz"), (90, 866, "2.4 GHz"), (60, 433, "5 GHz"), (20, 433, "5 GHz")]
    calls = ",".join(f"carries({{signal_pct:{s},rx_mbps:{r},band:'{b}'}})" for s, r, b in tries)
    out = subprocess.run([node, "-e", body + f"console.log(JSON.stringify([{calls}]))"], capture_output=True, text=True, timeout=30)
    assert json.loads(out.stdout) == ["Best", "Balanced", "Balanced", "High", ""]


def test_setup_check_never_overrides_your_own_settings():
    fit = APP[APP.index("async function fitQuality"):APP.index("function wirePair")]
    assert "S.cfg.consoles.length !== 1 || changedRows()" in fit


def test_only_one_fixed_page_can_be_opened():
    from psrelay.ui import app

    src = Path(app.__file__).read_text(encoding="utf-8")
    assert "webbrowser.open(self.PROJECT)" in src and "def open_project(self):" in src
