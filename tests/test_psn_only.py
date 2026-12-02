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


def run_psn_only(monkeypatch, discovered, signed_in=True, hosts=None, lan_search="yes"):
    from psrelay.core import engine

    launched, added = {}, []
    monkeypatch.setattr(engine, "find_engine", lambda: chiaki.Path("psrelay-engine.exe"))
    monkeypatch.setattr(engine, "owner_window", lambda: None)
    monkeypatch.setattr(chiaki, "registered_hosts", lambda: list(hosts or []))
    monkeypatch.setattr(network, "discover", lambda *a, **k: discovered)
    monkeypatch.setattr(network, "console_awake", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no LAN probe")))
    monkeypatch.setattr(psn, "ensure_fresh", lambda a: a)
    monkeypatch.setattr(runner.StreamSession, "_launch", lambda self, cmd, wd, stdin_text=None: launched.update(cmd=cmd, wd=wd, stdin=stdin_text))
    acc = psn.Account("p", "KgAAAAAAAAA=", "42", "RT", auth_token="AT", expires_at=time.time() + 3600, duid="0000000700410080" + "ab" * 16) if signed_in else None
    events = []
    cfg = AppConfig()
    cfg.lan_search = lan_search
    s = runner.StreamSession(cfg, Console("Holiday PS5", "", "Holiday PS5", duid="00aa"), events.append, psn_account=acc)
    s._start()
    return s, launched, None, events, added


def test_psn_only_console_connects_through_psn_with_psrelays_engine(monkeypatch):
    s, launched, _, events, _ = run_psn_only(monkeypatch, [])
    assert s.mode == "away" and s.engine == "psrelay"
    assert "duid=00aa" in launched["stdin"]() and "psn_token=AT" in launched["stdin"]()


def test_psn_only_console_found_at_home_asks_to_link_once(monkeypatch):
    here = [Discovered("192.168.1.50", "Holiday PS5", True, "PS5")]
    s, launched, _, events, _ = run_psn_only(monkeypatch, here)
    assert not launched
    assert any(e["type"] == "pair_on_lan" and e["host"] == "192.168.1.50" for e in events)
    assert events[-1]["state"] == "failed"


def test_psn_only_console_needs_psn(monkeypatch):
    s, launched, _, events, _ = run_psn_only(monkeypatch, [], signed_in=False)
    assert not launched and "Sign in to PSN" in events[-1]["reason"]


def test_sony_server_errors_arent_blamed_on_the_sign_in(monkeypatch):
    import io, urllib.error, urllib.request
    import pytest
    from psrelay.core import psn
    calls = []

    def fail(req, timeout=0):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b"{}"))
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    monkeypatch.setattr(psn.time, "sleep", lambda s: None)
    req = urllib.request.Request("https://web.np.playstation.com/api/x")
    with pytest.raises(psn.PSNError) as e:
        psn._json(req)
    assert "busy or down" in str(e.value) and len(calls) > 1   # retried, then a server message


def test_no_network_search_without_permission(monkeypatch):
    here = [Discovered("192.168.1.50", "Holiday PS5", True, "PS5")]
    searched = []
    monkeypatch.setattr(network, "discover", lambda *a, **k: searched.append(1) or here)
    for answer in ("ask", "no"):
        s, launched, _, events, _ = run_psn_only(monkeypatch, here, lan_search=answer)
        assert launched  # straight through PSN
    # run_psn_only patches discover again; check its own stub wasn't reached either
    assert not any(e.get("type") == "pair_on_lan" for e in events)
