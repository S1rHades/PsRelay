"""v2.27: a VPN is recognised and named when it stops a PSN connection (20 and
21 Dec logs: 0 of 20 connections through a VPN reached a picture)."""

import sys

import pytest

from psrelay.core import hwcheck, report
from psrelay.core.watchdog import State, Status

BLOCKED = "QUIT 2 PSN found your PS5 but couldn't open a connection to it. A router or firewall on one side is blocking it"
DIED = "QUIT 2 Unknown Error in Stream Connection"


def _report(line, kind="vpn", route="away"):
    r = report.StreamReport("PS5")
    r.route, r.network = route, {"kind": kind}
    r.feed_line("READY decode=hw")
    r.feed_line(line)
    return r


def test_an_adapter_without_hardware_is_a_vpn_whatever_its_name():
    assert hwcheck.parse_adapter("False|Acme Secure Link\n")
    assert hwcheck.parse_adapter("True|TAP-Windows Adapter V9")
    assert not hwcheck.parse_adapter("True|Realtek PCIe GbE Family Controller")
    assert not hwcheck.parse_adapter("False|Hyper-V Virtual Ethernet Adapter")
    assert not hwcheck.parse_adapter("False|Bluetooth Device (Personal Area Network)")
    assert hwcheck.parse_adapter("False|")  # not listed: a VPN made in Windows Settings
    assert not hwcheck.parse_adapter("")  # Windows didn't say


def test_link_kind_asks_about_an_adapter_with_a_plain_name(monkeypatch):
    monkeypatch.setattr("psrelay.core.network.interface_for", lambda host: "Acme")
    monkeypatch.setattr(hwcheck, "sys", type("Sys", (), {"platform": "win32"}))
    monkeypatch.setattr(hwcheck.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""}))
    for info, kind in (("False|Acme Secure Link", "vpn"), ("True|Realtek PCIe GbE", "ethernet")):
        monkeypatch.setattr(hwcheck, "adapter_info", lambda iface, v=info: v)
        assert hwcheck.detect_link("1.1.1.1").kind == kind


@pytest.mark.skipif(sys.platform != "win32", reason="asks Windows")
def test_windows_answers_about_the_adapter_in_use():
    from psrelay.core.network import interface_for

    info = hwcheck.adapter_info(interface_for("1.1.1.1"))
    hardware, _, desc = info.strip().partition("|")
    assert hardware in ("True", "False") and desc, info  # found by name
    assert hwcheck.adapter_info("No Such Adapter").strip() == "False|"


def test_a_failed_connection_through_a_vpn_names_the_vpn():
    for line in (BLOCKED, DIED):
        e = _report(line).ending()
        assert "VPN" in e.title and "VPN off" in e.tip


def test_other_failures_keep_their_own_reason():
    assert "VPN" not in _report(BLOCKED, kind="wifi").ending().title
    assert "VPN" not in _report(BLOCKED, route="home").ending().title
    assert "VPN" not in _report("QUIT 2 Console asks for a login PIN").ending().title


def test_only_a_picture_through_the_vpn_clears_it():
    for before, blamed in (("wifi", True), ("vpn", False)):  # 21 Dec: a picture on Wi-Fi, then the VPN came on
        r = report.StreamReport("PS5")
        r.route, r.network = "away", {"kind": before}
        for line in ("READY decode=hw", "FIRST_FRAME", "QUIT 2 The picture froze: no new frames from the PS5 for a few seconds"):
            r.feed_line(line)
        r.network = {"kind": "vpn"}
        r.feed_line("READY decode=hw")
        r.feed_line(BLOCKED)
        assert ("VPN" in r.ending().title) is blamed


def test_reconnecting_screen_names_the_vpn_and_every_try_checks_again(tmp_path, monkeypatch):
    from psrelay.core import config, runner

    monkeypatch.setattr(config, "app_dir", lambda: tmp_path)
    cfg, c = config.AppConfig(), config.Console("PS5", "", "PS5-1")
    cfg.consoles = [c]
    events = []
    s = runner.StreamSession(cfg, c, events.append)
    s.report = _report(BLOCKED)
    s._on_watchdog(Status(state=State.RECOVERING, reason="stopped unexpectedly", recoveries=1))
    assert "VPN" in events[-1]["reason"]
    s._on_watchdog(Status(state=State.RECOVERING, reason="losing packets", recoveries=1, line_loss_pct=8.0))
    assert events[-1]["reason"] == "losing packets"

    monkeypatch.setattr(hwcheck, "detect_link", lambda host: hwcheck.Link(kind="wifi", speed_mbps=1201))
    monkeypatch.setattr(runner.threading, "Thread", lambda target, **kw: type("T", (), {"start": staticmethod(target)}))
    s._on_watchdog(Status(state=State.STARTING, reason="Reconnecting"))
    assert s.report.network["kind"] == "wifi"
