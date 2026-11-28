import json
import os
import stat
import sys

import pytest

from psrelay.core import chiaki
from psrelay.core.config import AppConfig, Console, StreamSettings


def test_command_line():
    cfg = AppConfig()
    cfg.stream.window = "fullscreen"
    cmd = chiaki.build_stream_command(chiaki.Path("C:/chiaki/chiaki.exe"), Console("Living", "192.168.1.20", "PS5-123"), cfg)
    # Options before "stream": chiaki-ng treats anything after it as positional.
    assert cmd[-3:] == ["stream", "PS5-123", "192.168.1.20"]
    assert cmd.index("--fullscreen") < cmd.index("stream")
    assert cmd.count("--exit-app-on-stream-exit") == 1 and cmd.index("--exit-app-on-stream-exit") < cmd.index("stream")
    cfg.dualsense_haptics = True
    assert "--dualsense" in chiaki.build_stream_command(chiaki.Path("c"), Console("a", "1.2.3.4", "n"), cfg)[:-3]
    cfg.exit_on_stream_end = False
    assert "--exit-app-on-stream-exit" not in chiaki.build_stream_command(chiaki.Path("c"), Console("a", "1.2.3.4", "n"), cfg)


def test_stream_in_psrelay_is_a_normal_vulkan_window():
    cfg = AppConfig()  # default: the stream shows inside PSRelay
    cmd = chiaki.build_stream_command(chiaki.Path("c"), Console("a", "1.2.3.4", "n"), cfg)
    assert "--fullscreen" not in cmd  # PSRelay frames it; chiaki-ng must not go full screen itself
    v = chiaki.to_chiaki_values(cfg.stream)
    assert v["window_type"] == "Adjust Manually" and v["renderer"] == "vulkan"
    cfg.stream.renderer = "opengl"; cfg.stream.window = "fullscreen"
    v = chiaki.to_chiaki_values(cfg.stream)
    assert v["window_type"] == "Fullscreen" and v["renderer"] == "opengl"
    cfg.stream.renderer = "opengl es"  # not a chiaki-ng backend on Windows
    assert chiaki.to_chiaki_values(cfg.stream)["renderer"] == "vulkan"


def test_settings_use_chiaki_ng_formats_with_backup(tmp_path):
    # Formats from chiaki-ng 1.10.1 gui/src/settings.cpp
    store = chiaki.MemoryStore({"settings/bitrate_local_ps5": 10000})
    backup = tmp_path / "backup.json"
    chiaki.apply_stream_settings(store, StreamSettings(bitrate_mbps=40, resolution=720, fps=60, codec="h265_hdr", hw_decoder="auto"), backup)
    d = store.data
    assert d["settings/resolution_local_ps5"] == "720p" and d["settings/resolution_remote_ps5"] == "720p"
    assert d["settings/fps_local_ps5"] == 60 and isinstance(d["settings/fps_local_ps5"], int)
    assert d["settings/bitrate_local_ps5"] == 40000 and d["settings/bitrate_remote_ps5"] == 40000
    assert d["settings/codec_local_ps5"] == "h265_hdr"
    assert d["settings/hw_decoder"] == "auto"
    assert "settings/resolution" not in d  # legacy key would trigger chiaki-ng's migration
    assert json.loads(backup.read_text())["settings/bitrate_local_ps5"] == 10000
    chiaki.apply_stream_settings(store, StreamSettings(bitrate_mbps=15), backup)
    assert json.loads(backup.read_text())["settings/bitrate_local_ps5"] == 10000


def test_ini_store_preserves_other_keys(tmp_path):
    ini = tmp_path / "Chiaki.ini"
    ini.write_text("[General]\nfoo=bar\n\n[settings]\nlog_verbose=true\n")
    store = chiaki.IniStore(ini)
    chiaki.apply_stream_settings(store, StreamSettings(bitrate_mbps=25))
    text = ini.read_text()
    assert "foo=bar" in text and "log_verbose=true" in text and "bitrate_local_ps5=25000" in text
    assert store.read("settings/fps_local_ps5") == "60"


def test_psn_handoff_writes_chiaki_keys():
    store = chiaki.MemoryStore()
    chiaki.write_psn(store, "KgAAAAAAAAA=", "AT", "RT", 0)
    assert store.data["settings/psn_account_id"] == "KgAAAAAAAAA="
    assert store.data["settings/psn_refresh_token"] == "RT"
    assert store.data["settings/psn_auth_token_expiry"].endswith("UTC")
    chiaki.clear_psn(store)
    assert store.data["settings/psn_account_id"] == ""


def test_qt_bytearray_and_wake_credential():
    raw = b"1a2b3c4d" + b"\x00" * 8
    as_reg_binary = ("@ByteArray(" + raw.decode("latin-1") + ")").encode("utf-16-le")
    assert chiaki.qt_bytearray(as_reg_binary) == raw
    assert chiaki.qt_bytearray("@ByteArray(abc)") == b"abc"
    assert chiaki.wake_credential(raw) == 0x1A2B3C4D
    assert chiaki.wake_credential(b"zz") is None
    assert chiaki.wake_credential(b"123456789") is None  # longer than 8: chiaki-ng rejects it too


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in")
def test_find_and_list(tmp_path):
    exe = tmp_path / "chiaki"
    exe.write_text("#!/bin/sh\necho '[I] Qt startup noise'\necho 'Host: PS5-123 '\necho 'Host: PS5-456 '\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    assert chiaki.find_chiaki(str(tmp_path)) == exe
    assert chiaki.list_registered(exe) == ["PS5-123", "PS5-456"]
    assert chiaki.find_chiaki(str(tmp_path / "missing")) is None


def test_qt_registry_encoding_roundtrips_through_our_reader():
    from psrelay.core.regist import Registered

    key = b"5ab7c32a" + bytes(8)
    kind, data = chiaki.qt_reg_encode(key)
    assert kind == chiaki.REG_BINARY  # contains NULs -> REG_BINARY UTF-16LE, as QSettings does
    assert chiaki.qt_bytearray(data) == key
    assert chiaki.qt_reg_encode(1000100) == (chiaki.REG_DWORD, 1000100)
    assert chiaki.qt_reg_encode("PS5-321") == (chiaki.REG_SZ, "PS5-321")
    assert chiaki.qt_reg_encode(b"\xa1\xb2\xc3\xd4\xe5\xf6") == (chiaki.REG_SZ, "@ByteArray(\xa1\xb2\xc3\xd4\xe5\xf6)")
    rec = chiaki.host_record(Registered("PS5-321", key, bytes(16), 2, bytes(6)))
    assert set(rec) == {"target", "ap_ssid", "ap_bssid", "ap_key", "ap_name", "server_nickname", "server_mac", "rp_regist_key", "rp_key_type", "rp_key", "console_pin"}
    assert rec["target"] == 1000100
    assert chiaki.wake_credential(chiaki.qt_bytearray(chiaki.qt_reg_encode(rec["rp_regist_key"])[1])) == 0x5AB7C32A
