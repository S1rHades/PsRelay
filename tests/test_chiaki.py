import stat
import sys

import pytest

from psrelay.core import chiaki


def test_ini_store_preserves_other_keys(tmp_path):
    ini = tmp_path / "Chiaki.ini"
    ini.write_text("[General]\nfoo=bar\n\n[settings]\nlog_verbose=true\n")
    store = chiaki.IniStore(ini)
    store.write("settings/psn_account_id", "KgAAAAAAAAA=")
    text = ini.read_text()
    assert "foo=bar" in text and "log_verbose=true" in text and "psn_account_id=KgAAAAAAAAA=" in text
    assert store.read("settings/log_verbose") == "true"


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
