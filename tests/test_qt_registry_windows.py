"""Windows only: what PSRelay writes is what chiaki-ng's Qt reads, and back.

Uses Qt's own QSettings (PySide6) on a scratch registry location
(HKCU\\Software\\PSRelayTest\\Chiaki), exactly as chiaki-ng's
Settings::GetRegisteredHosts / RegisteredHost::LoadFromSettings read it.
"""

import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
QtCore = pytest.importorskip("PySide6.QtCore")

from psrelay.core import chiaki  # noqa: E402
from psrelay.core.regist import Registered  # noqa: E402

ROOT = r"Software\PSRelayTest\Chiaki"


@pytest.fixture(autouse=True)
def clean_registry():
    import winreg

    def wipe():
        try:
            import subprocess

            subprocess.run(["reg", "delete", r"HKCU\Software\PSRelayTest", "/f"], capture_output=True)
        except OSError:
            pass

    wipe()
    yield
    wipe()


def qsettings():
    s = QtCore.QSettings("PSRelayTest", "Chiaki")
    s.sync()
    return s


def test_psrelay_write_qt_read():
    key = b"5ab7c32a" + bytes(8)
    rp_key = bytes(range(16))
    mac = bytes.fromhex("a1b2c3d4e5f6")
    chiaki.save_registered_host(Registered("PS5-321", key, rp_key, 2, mac), ROOT)
    s = qsettings()
    n = s.beginReadArray("registered_hosts")
    assert n == 1
    s.setArrayIndex(0)
    assert s.value("server_nickname") == "PS5-321"
    assert bytes(s.value("rp_regist_key")) == key
    assert bytes(s.value("rp_key")) == rp_key
    assert bytes(s.value("server_mac")) == mac
    assert int(s.value("target")) == 1000100
    assert int(s.value("rp_key_type")) == 2
    s.endArray()


def test_pairing_same_console_again_replaces_it():
    mac = bytes.fromhex("a1b2c3d4e5f6")
    chiaki.save_registered_host(Registered("Old", b"11111111" + bytes(8), bytes(16), 2, mac), ROOT)
    chiaki.save_registered_host(Registered("New", b"22222222" + bytes(8), bytes(16), 2, mac), ROOT)
    s = qsettings()
    assert s.beginReadArray("registered_hosts") == 1
    s.setArrayIndex(0)
    assert s.value("server_nickname") == "New"
    s.endArray()


def test_qt_write_psrelay_read():
    s = QtCore.QSettings("PSRelayTest", "Chiaki")
    s.beginWriteArray("registered_hosts")
    s.setArrayIndex(0)
    s.setValue("server_nickname", "PS5-777")
    s.setValue("rp_regist_key", QtCore.QByteArray(b"1a2b3c4d" + bytes(8)))
    s.setValue("rp_key", QtCore.QByteArray(bytes(range(16))))
    s.setValue("target", 1000100)
    s.endArray()
    s.sync()
    hosts = chiaki.registered_hosts(ROOT)
    assert hosts == [{"nickname": "PS5-777", "regist_key": b"1a2b3c4d" + bytes(8), "target": 1000100, "mac": b"",
                      "rp_key": bytes(range(16)), "psn_only": False}]  # rp_key: the engine's "morning" key
    assert chiaki.wake_credential(hosts[0]["regist_key"]) == 0x1A2B3C4D


def test_controller_mapping_saved_where_qt_reads_it():
    from psrelay.core import controls

    controls.save_mapping("0x054c:0x0ce6", "PS5 Controller,a:b1,b:b0", ROOT)
    controls.save_mapping("0x045e:0x0b13", "Xbox Controller,a:b0", ROOT)
    controls.save_mapping("0x054c:0x0ce6", "PS5 Controller,a:b2,b:b0", ROOT)  # replace, not duplicate
    s = qsettings()
    n = s.beginReadArray("controller_mappings")
    got = {}
    for i in range(n):
        s.setArrayIndex(i)
        got[s.value("vidpid")] = s.value("controller_mapping")
    s.endArray()
    assert got == {"0x054c:0x0ce6": "PS5 Controller,a:b2,b:b0", "0x045e:0x0b13": "Xbox Controller,a:b0"}
    assert controls.load_mapping("0x054c:0x0ce6", ROOT) == "PS5 Controller,a:b2,b:b0"
    controls.save_mapping("0x054c:0x0ce6", None, ROOT)  # Restore Default Layout
    s = qsettings()
    assert s.beginReadArray("controller_mappings") == 1
    s.endArray()


def test_psn_console_entry_is_what_qt_reads_and_lan_pairing_replaces_it():
    """A console added through PSN: chiaki-ng needs a registered host with its
    nickname (updatePsnHosts). Pairing it on the network later replaces it."""
    assert chiaki.add_psn_console("Holiday PS5", "00aabbcc", ROOT)
    chiaki.add_psn_console("Holiday PS5", "00aabbcc", ROOT)  # adding again keeps one entry
    hosts = chiaki.registered_hosts(ROOT)
    assert [h["nickname"] for h in hosts] == ["Holiday PS5"] and hosts[0]["psn_only"]
    s = qsettings()
    assert s.beginReadArray("registered_hosts") == 1
    s.setArrayIndex(0)
    assert s.value("server_nickname") == "Holiday PS5"
    assert int(s.value("target")) == 1000100
    assert bytes(s.value("server_mac")) == chiaki.psn_entry_mac("00aabbcc")
    s.endArray()
    real = Registered("Holiday PS5", b"5ab7c32a" + bytes(8), bytes(range(16)), 2, bytes.fromhex("a1b2c3d4e5f6"))
    chiaki.save_registered_host(real, ROOT)
    hosts = chiaki.registered_hosts(ROOT)
    assert len(hosts) == 1 and not hosts[0]["psn_only"] and hosts[0]["mac"] == real.mac
    assert not chiaki.add_psn_console("Holiday PS5", "00aabbcc", ROOT)  # already paired for real
