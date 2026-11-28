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
    s.setValue("target", 1000100)
    s.endArray()
    s.sync()
    hosts = chiaki.registered_hosts(ROOT)
    assert hosts == [{"nickname": "PS5-777", "regist_key": b"1a2b3c4d" + bytes(8), "target": 1000100}]
    assert chiaki.wake_credential(hosts[0]["regist_key"]) == 0x1A2B3C4D
