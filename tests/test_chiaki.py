import json
import os
import stat
import sys

import pytest

from psrelay.core import chiaki
from psrelay.core.config import AppConfig, Console, StreamSettings


def test_command_line():
    cfg = AppConfig()
    cmd = chiaki.build_stream_command(chiaki.Path("C:/chiaki/chiaki.exe"), Console("Living", "192.168.1.20", "PS5-123"), cfg)
    assert cmd[1:4] == ["stream", "PS5-123", "192.168.1.20"]
    assert "--fullscreen" in cmd and cmd.count("--exit-app-on-stream-exit") == 1
    cfg.exit_on_stream_end = False
    assert "--exit-app-on-stream-exit" not in chiaki.build_stream_command(chiaki.Path("c"), Console("a", "1.2.3.4", "n"), cfg)


def test_settings_written_to_every_known_key_with_backup(tmp_path):
    store = chiaki.MemoryStore({"settings/bitrate": 10000})
    backup = tmp_path / "backup.json"
    chiaki.apply_stream_settings(store, StreamSettings(bitrate_mbps=40, resolution=720, fps=60, codec="h265_hdr"), backup)
    assert store.data["settings/bitrate"] == 40000
    assert store.data["settings/bitrate_local_ps5"] == 40000
    assert store.data["settings/resolution_local_ps5"] == "720"
    assert store.data["settings/codec"] == "h265_hdr"
    assert store.data["settings/hw_decoder"] == "d3d11va"
    assert json.loads(backup.read_text())["settings/bitrate"] == 10000
    # A second apply must not overwrite the user's original backup.
    chiaki.apply_stream_settings(store, StreamSettings(bitrate_mbps=15), backup)
    assert json.loads(backup.read_text())["settings/bitrate"] == 10000


def test_ini_store_preserves_other_keys(tmp_path):
    ini = tmp_path / "Chiaki.ini"
    ini.write_text("[General]\nfoo=bar\n\n[settings]\nlog_verbose=true\n")
    store = chiaki.IniStore(ini)
    chiaki.apply_stream_settings(store, StreamSettings(bitrate_mbps=25))
    text = ini.read_text()
    assert "foo=bar" in text and "log_verbose=true" in text and "bitrate=25000" in text
    assert store.read("settings/fps") == "60"


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell-script stand-in")
def test_find_and_list(tmp_path):
    exe = tmp_path / "chiaki"
    exe.write_text("#!/bin/sh\necho '[I] Qt startup noise'\necho 'PS5-123'\necho 'PS5-456'\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    assert chiaki.find_chiaki(str(tmp_path)) == exe
    assert chiaki.list_registered(exe) == ["PS5-123", "PS5-456"]
    assert chiaki.find_chiaki(str(tmp_path / "missing")) is None
