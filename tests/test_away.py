"""Away-from-home routing and the PSN console list (both from chiaki-ng's source)."""

import time

from psrelay.core import chiaki, psn, runner
from psrelay.core.config import AppConfig, Console


def test_device_list_parsed_like_chiaki_ng():
    data = {"clients": [
        {"duid": "00aa", "device": {"name": "Living Room PS5", "enabledFeatures": ["remotePlay", "x"]}},
        {"duid": "00bb", "device": {"name": "Bedroom PS5", "enabledFeatures": []}},
        {"duid": 5, "device": {"name": "bad"}},
    ]}
    assert psn.parse_device_list(data) == [
        {"duid": "00aa", "name": "Living Room PS5", "remote_play": True},
        {"duid": "00bb", "name": "Bedroom PS5", "remote_play": False},
    ]


def test_away_command_has_no_stream_subcommand():
    cfg = AppConfig()
    cmd = chiaki.build_away_command(chiaki.Path("chiaki.exe"), cfg)
    assert "stream" not in cmd and "--exit-app-on-stream-exit" in cmd


def test_prepare_and_restore_away_settings():
    store = chiaki.MemoryStore({"settings/window_type": "Adjust Manually"})
    prev = chiaki.prepare_away(store, b"\xa1\xb2\xc3\xd4\xe5\xf6")
    assert store.data["settings/auto_connect_mac"] == b"\xa1\xb2\xc3\xd4\xe5\xf6"
    assert store.data["settings/window_type"] == "Adjust Manually"  # PSRelay's stream window choice is kept
    chiaki.restore_away(store, prev)
    assert store.data["settings/auto_connect_mac"] == b""  # chiaki-ng won't auto-connect later
    assert store.data["settings/window_type"] == "Adjust Manually"


def test_ensure_fresh_refreshes_only_when_needed(monkeypatch, tmp_path):
    monkeypatch.setattr(psn, "_path", lambda: tmp_path / "a.bin")
    calls = []
    monkeypatch.setattr(psn, "refresh", lambda rt: calls.append(rt) or {"access_token": "NEW", "refresh_token": "RT2", "expires_in": 3600})
    acc = psn.Account("p", "id", "1", "RT", auth_token="OLD", expires_at=time.time() + 3600)
    assert psn.ensure_fresh(acc).auth_token == "OLD" and not calls
    acc.expires_at = time.time() + 30
    assert psn.ensure_fresh(acc).auth_token == "NEW" and calls == ["RT"] and acc.refresh_token == "RT2"


class Recorder:
    def __init__(self):
        self.events = []

    def __call__(self, e):
        self.events.append(e)


def route_for(monkeypatch, lan_state, signed_in):
    """Run StreamSession._start up to the launch decision with everything external faked.

    PSRelay's engine streams on every route; chiaki-ng isn't started."""
    from psrelay.core import engine, network

    launched = {}
    monkeypatch.setattr(engine, "find_engine", lambda: chiaki.Path("psrelay-engine.exe"))
    monkeypatch.setattr(engine, "owner_window", lambda: None)
    monkeypatch.setattr(chiaki, "find_chiaki", lambda p: (_ for _ in ()).throw(AssertionError("chiaki-ng must not be needed to stream")))
    monkeypatch.setattr(chiaki, "registered_hosts", lambda: [{"nickname": "PS5-1", "regist_key": b"1a2b3c4d" + bytes(8), "rp_key": bytes(range(16)),
                                                              "target": 1000100, "mac": b"\x01\x02\x03\x04\x05\x06"}])
    monkeypatch.setattr(network, "console_awake", lambda host, timeout=0.5: lan_state)
    monkeypatch.setattr(network, "discover", lambda *a, **k: [])
    monkeypatch.setattr(network, "send_wakeup", lambda *a: None)
    monkeypatch.setattr(psn, "ensure_fresh", lambda a: a)
    monkeypatch.setattr(psn, "list_consoles", lambda token: [{"duid": "00aa", "name": "PS5", "remote_play": True}])
    monkeypatch.setattr(runner.StreamSession, "_launch", lambda self, cmd, wd, stdin_text=None: launched.update(cmd=cmd, wd=wd, stdin=stdin_text))
    acc = psn.Account("p", "KgAAAAAAAAA=", "42", "RT", auth_token="AT", expires_at=time.time() + 3600, duid="0000000700410080" + "ab" * 16) if signed_in else None
    rec = Recorder()
    s = runner.StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), rec, psn_account=acc)
    s._start()
    return s, launched, rec


def _stdin(launched):
    t = launched["stdin"]
    return t() if callable(t) else t


def test_on_home_network_uses_direct_stream_even_when_signed_in(monkeypatch):
    s, launched, _ = route_for(monkeypatch, True, True)
    assert s.mode == "home" and s.engine == "psrelay"
    assert "host=192.168.1.20" in _stdin(launched) and "psn_token" not in _stdin(launched)


def test_not_on_home_network_and_signed_in_goes_through_psn(monkeypatch):
    s, launched, rec = route_for(monkeypatch, None, True)
    assert s.mode == "away" and "psn_token=AT" in _stdin(launched) and "duid=00aa" in _stdin(launched)
    assert launched["wd"].handshake_timeout_s >= 60  # PSN connect takes longer
    assert {"type": "route", "mode": "away"} in rec.events


def test_not_on_home_network_and_signed_out_stays_direct(monkeypatch):
    s, launched, _ = route_for(monkeypatch, None, False)
    assert s.mode == "home" and "host=192.168.1.20" in _stdin(launched)
