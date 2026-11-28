"""Consoles added from the PSN account, with no local network involved."""

import time

from psrelay.core import chiaki, network, psn, runner
from psrelay.core.config import AppConfig, Console
from psrelay.core.network import Discovered


def test_psn_console_round_trips_without_a_host():
    c = Console.from_dict({"name": "Holiday PS5", "host": "", "nickname": "Holiday PS5", "duid": "00aa"})
    assert c is not None and c.psn_only and c.host == ""
    assert Console.from_dict({"name": "x", "host": "", "nickname": "x"}) is None  # no host and no PSN id


def test_psn_entry_mac_is_stable_and_never_a_real_nic():
    m = chiaki.psn_entry_mac("00aabbccdd")
    assert m == chiaki.psn_entry_mac("00aabbccdd") and len(m) == 6
    assert m[0] & 0x02 and not m[0] & 0x01  # locally administered, unicast
    e = chiaki.psn_entry("Holiday PS5", "00aabbccdd")
    rec = chiaki.host_record(e)
    assert rec["server_nickname"] == "Holiday PS5" and rec["target"] == 1000100 and rec["ap_name"] == chiaki.PSN_ENTRY_TAG


def run_psn_only(monkeypatch, discovered, signed_in=True, hosts=None):
    launched, added = {}, []
    store = chiaki.MemoryStore()
    monkeypatch.setattr(chiaki, "find_chiaki", lambda p: chiaki.Path("chiaki.exe"))
    monkeypatch.setattr(chiaki, "detect_store", lambda exe: store)
    monkeypatch.setattr(chiaki, "apply_stream_settings", lambda *a, **k: {})
    reg = list(hosts or [])
    monkeypatch.setattr(chiaki, "registered_hosts", lambda: reg)

    def add(nick, duid):
        added.append((nick, duid))
        reg.append({"nickname": nick, "mac": chiaki.psn_entry_mac(duid), "regist_key": bytes(16), "target": 1000100, "psn_only": True})
        return True
    monkeypatch.setattr(chiaki, "add_psn_console", add)
    monkeypatch.setattr(network, "discover", lambda *a, **k: discovered)
    monkeypatch.setattr(network, "console_awake", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no LAN probe")))
    monkeypatch.setattr(psn, "ensure_fresh", lambda a: a)
    monkeypatch.setattr(runner.StreamSession, "_launch", lambda self, cmd, wd: launched.update(cmd=cmd, wd=wd))
    acc = psn.Account("p", "KgAAAAAAAAA=", "42", "RT", auth_token="AT", expires_at=time.time() + 3600, duid="0000000700410080" + "ab" * 16) if signed_in else None
    events = []
    s = runner.StreamSession(AppConfig(), Console("Holiday PS5", "", "Holiday PS5", duid="00aa"), events.append, psn_account=acc)
    s._start()
    return s, launched, store, events, added


def test_psn_only_console_connects_through_psn_and_creates_the_entry(monkeypatch):
    s, launched, store, events, added = run_psn_only(monkeypatch, [])
    assert added == [("Holiday PS5", "00aa")]
    assert s.mode == "away" and "stream" not in launched["cmd"]
    assert store.data["settings/auto_connect_mac"] == chiaki.psn_entry_mac("00aa")


def test_psn_only_console_found_at_home_asks_to_link_once(monkeypatch):
    here = [Discovered("192.168.1.50", "Holiday PS5", True, "PS5")]
    s, launched, _, events, _ = run_psn_only(monkeypatch, here)
    assert not launched
    assert any(e["type"] == "pair_on_lan" and e["host"] == "192.168.1.50" for e in events)
    assert events[-1]["state"] == "failed"


def test_psn_only_console_needs_psn(monkeypatch):
    s, launched, _, events, _ = run_psn_only(monkeypatch, [], signed_in=False)
    assert not launched and "Sign in to PSN" in events[-1]["reason"]
