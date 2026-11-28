"""PSRelay's own engine: what it's told, and when PSRelay uses it."""

import time

from psrelay.core import chiaki, engine, network, psn, runner
from psrelay.core.config import AppConfig, Console, StreamSettings

HOST = {"nickname": "PS5-1", "regist_key": b"1a2b3c4d" + bytes(8), "rp_key": bytes(range(16)),
        "target": 1000100, "mac": b"\x01\x02\x03\x04\x05\x06", "psn_only": False}


def parse(text):
    assert text.endswith("END\n")
    return dict(line.split("=", 1) for line in text.splitlines()[:-1])


def test_connect_config_has_what_libchiaki_needs():
    s = StreamSettings(bitrate_mbps=25, resolution=720, fps=60, codec="h264", hw_decoder="auto")
    c = parse(engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s))
    assert c["host"] == "192.168.1.20" and c["ps5"] == "1"
    assert bytes.fromhex(c["regist_key"]) == b"1a2b3c4d" + bytes(8)  # 16 bytes, zero-padded
    assert bytes.fromhex(c["morning"]) == bytes(range(16))
    assert (c["width"], c["height"], c["fps"], c["bitrate_kbps"], c["codec"]) == ("1280", "720", "60", "25000", "h264")
    assert c["decoder"] == "vulkan"
    s.hw_decoder = "none"
    assert parse(engine.connect_config(Console("PS5", "1.2.3.4", "n"), HOST, s))["decoder"] == "software"


def start(monkeypatch, engine_setting, exe="engine.exe", host=HOST):
    launched = {}
    store = chiaki.MemoryStore()
    monkeypatch.setattr(chiaki, "find_chiaki", lambda p: chiaki.Path("chiaki.exe"))
    monkeypatch.setattr(chiaki, "detect_store", lambda exe: store)
    monkeypatch.setattr(chiaki, "apply_stream_settings", lambda *a, **k: {})
    monkeypatch.setattr(chiaki, "registered_hosts", lambda: [host])
    monkeypatch.setattr(network, "console_awake", lambda *a, **k: True)
    monkeypatch.setattr(engine, "find_engine", lambda: chiaki.Path(exe) if exe else None)
    monkeypatch.setattr(engine, "owner_window", lambda: None)
    monkeypatch.setattr(runner.StreamSession, "_launch", lambda self, cmd, wd, stdin_text=None: launched.update(cmd=cmd, stdin=stdin_text))
    cfg = AppConfig()
    cfg.stream.engine = engine_setting
    events = []
    s = runner.StreamSession(cfg, Console("PS5", "192.168.1.20", "PS5-1"), events.append)
    s._start()
    return s, launched, events


def test_own_engine_gets_keys_on_stdin_not_the_command_line(monkeypatch):
    s, launched, _ = start(monkeypatch, "psrelay")
    assert s.engine == "psrelay" and launched["cmd"] == ["engine.exe"]
    assert "regist_key=" in launched["stdin"] and all("1a2b" not in a for a in launched["cmd"])


def test_chiaki_ng_stays_the_default(monkeypatch):
    s, launched, _ = start(monkeypatch, "chiaki")
    assert s.engine == "chiaki" and launched["cmd"][-3] == "stream" and launched["stdin"] is None


def test_falls_back_to_chiaki_ng_without_the_engine_or_keys(monkeypatch):
    s, launched, events = start(monkeypatch, "psrelay", exe=None)
    assert s.engine == "chiaki" and launched["cmd"][-3] == "stream"
    s, launched, _ = start(monkeypatch, "psrelay", host={**HOST, "psn_only": True})
    assert s.engine == "chiaki"
