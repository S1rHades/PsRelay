"""v2.40: home and connecting (ideas D1, D2, D4, D7, D8, E1, E3, E4, E5, E7, E8)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from psrelay.core import wifi
from psrelay.core.config import CONSOLE_MODELS, DIM_HOURS, AppConfig, Console
from psrelay.core.report import BLOCKED_WHY, REASONS

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
KOTLIN = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")


def test_every_model_has_both_drawings_and_every_list_agrees():
    for m in CONSOLE_MODELS:
        for off in ("", "-off"):
            assert (WEB / f"console{'-' + m if m else ''}{off}.svg").exists()
    page = re.search(r"const MODELS = \[(.*?)\];", APP).group(1)
    assert tuple(re.findall(r'\["([^"]*)",', page)) == CONSOLE_MODELS
    assert tuple(re.findall(r'"([^"]*)"', re.search(r"val MODELS = setOf\((.*?)\)", KOTLIN).group(1))) == CONSOLE_MODELS


def test_model_and_dim_hour_survive_a_restart_and_reject_junk(tmp_path):
    c = {"name": "A", "host": "192.168.1.2", "nickname": "PS5-1"}
    assert Console.from_dict({**c, "model": "pro"}).model == "pro"
    assert Console.from_dict({**c, "model": "ps6"}).model == ""
    p = tmp_path / "config.json"
    for saved, want in ((21, 21), (3, 0), ("21", 0)):
        p.write_text(json.dumps({"dim_from": saved}))
        assert AppConfig.load(p).dim_from == want
    row = re.search(r'key: "dim_from".*?return \[\[0, "Off"\], \.\.\.\[([\d, ]+)\]', APP).group(1)
    assert (0, *(int(x) for x in row.split(","))) == DIM_HOURS
    assert "setOf(0, 20, 21, 22, 23)" in KOTLIN


def test_the_night_shade_never_covers_a_stream():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    rules = re.findall(r"^body\.night[^{]*::after", css, re.M)
    assert rules and all(":not(.streaming)" in r for r in rules)


def test_link_now(monkeypatch):
    from psrelay.core import network

    monkeypatch.setattr(network, "interface_for", lambda host: None)
    assert wifi.link_now() == {"kind": "unknown"}
    monkeypatch.setattr(network, "interface_for", lambda host: "Ethernet 2")
    assert wifi.link_now() == {"kind": "ethernet"}
    monkeypatch.setattr(network, "interface_for", lambda host: "Wi-Fi")
    monkeypatch.setattr(wifi.WifiPerformanceMode, "start", lambda self: self)
    monkeypatch.setattr(wifi.WifiPerformanceMode, "sample", lambda self: {"signal": 71})
    assert wifi.link_now() == {"kind": "wifi", "signal_pct": 71, "rx_mbps": None, "band": None}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_each_message_gets_the_picture_that_fits():
    said = {title: f"{title} {detail}" for _, _, title, detail, _ in REASONS}
    said["blocked"] = BLOCKED_WHY
    said["vpn"] = "Couldn't connect through your VPN"
    js = "global.window={};require(process.argv[1]);const s=JSON.parse(process.argv[2]);console.log(JSON.stringify(Object.fromEntries(Object.entries(s).map(([k,v])=>[k,window.FAILS.kindOf(v)]))))"
    out = json.loads(subprocess.run(["node", "-e", js, str(WEB / "fails.js"), json.dumps(said)], capture_output=True, text=True, check=True).stdout)
    want = {
        "blocked": "blocked", "vpn": "vpn", "Remote Play is busy on your PS5": "busy", "This PS5 asks for a login PIN": "pin",
        "Your PS5 and PSRelay don't agree on the Remote Play version": "update", "Remote Play crashed on your PS5": "ps5err",
        "Your PS5 refused the connection": "refused", "Your PS5 didn't answer through PSN": "ps5", "Couldn't reach your PS5": "ps5",
        "PSN couldn't connect you to your PS5": "router", "Sony's PSN servers were too slow to answer": "psn",
        "The streaming engine crashed": "device", "The stream window froze": "device", "Your graphics driver doesn't support Vulkan": "device",
        # Nobody knows which part it was: the line, not a part, is broken.
        "The PSN handshake with your PS5 didn't complete": "line", "The connection to your PS5 dropped": "line",
        "The connection stopped delivering video": "line", "The connection failed while the stream was starting": "line",
        "Couldn't connect to your PS5 through PSN": "line",
    }
    assert {k: out[k] for k in want} == want
