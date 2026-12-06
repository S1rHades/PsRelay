"""PSRelay's pairing port, checked against chiaki-ng's own C code.

tests/kat/regist_vectors.json was produced by compiling chiaki-ng v1.10.1's
lib/src/rpcrypt.c with tests/kat/regist_kat.c, so every byte below comes
from chiaki-ng, not from this port.
"""

import json
import random
import socket
import threading
from pathlib import Path

import pytest

from psrelay.core import regist

VECTORS = json.loads(Path(__file__).with_name("kat").joinpath("regist_vectors.json").read_text())["cases"]


@pytest.mark.parametrize("v", VECTORS, ids=lambda v: f"pin{v['pin']}")
def test_payload_matches_chiaki_ng_byte_for_byte(v):
    amb = bytes.fromhex(v["ambassador"])
    payload, crypt = regist.build_payload(amb, v["pin"], bytes.fromhex(v["account"]))
    assert crypt.bright.hex() == v["bright"]
    assert regist.aeropause(amb, 0x41 >> 3).hex() == v["aeropause"]
    assert payload.hex() == v["payload"]


@pytest.mark.parametrize("v", VECTORS, ids=lambda v: f"pin{v['pin']}")
def test_response_decryption_matches_chiaki_ng(v):
    _, crypt = regist.build_payload(bytes.fromhex(v["ambassador"]), v["pin"], bytes.fromhex(v["account"]))
    assert crypt.decrypt(bytes.fromhex(v["body"])).hex() == v["body_decrypted"]


def test_header_format():
    h = regist.build_header(587).decode()
    assert h.startswith("POST /sie/ps5/rp/sess/rgst HTTP/1.1\r\n HTTP/1.1\r\n")
    assert "Content-Length: 587\r\n" in h and h.endswith("RP-Version: 1.0\r\n\r\n")


def test_parse_response_payload():
    r = regist.parse_response_payload(
        "AP-Ssid: x\r\nPS5-Mac: a1b2c3d4e5f6\r\nPS5-RegistKey: 3561623763333261\r\n"
        "RP-KeyType: 2\r\nRP-Key: 00112233445566778899aabbccddeeff\r\nPS5-Nickname: PS5-321\r\n"
    )
    assert r.nickname == "PS5-321" and r.mac == bytes.fromhex("a1b2c3d4e5f6")
    assert r.regist_key == b"5ab7c32a" + bytes(8)  # zero-padded to 16, like chiaki-ng
    assert r.rp_key_type == 2 and len(r.rp_key) == 16
    with pytest.raises(regist.RegistError):
        regist.parse_response_payload("PS5-Nickname: x\r\n")


def test_reason_codes_come_from_chiaki_ng():
    assert "wrong or expired code" in regist._reason_text("80108b09")
    assert "already in use" in regist._reason_text("80108b10")
    assert "code 80108bff" in regist._reason_text("80108bff")


# --------------------------------------------------------------------------
# End to end against a fake PS5 on localhost (same wire protocol)
# --------------------------------------------------------------------------
class FakePS5:
    def __init__(self, pin: int, reply_code: int = 200):
        self.pin, self.reply_code = pin, reply_code
        # The same port number for UDP and TCP, like a PS5. A free UDP port can
        # still be refused for TCP on Windows (ranges reserved by Hyper-V/WinNAT:
        # WinError 10013 on a CI runner), so try a few until both bind. Half
        # the tries use ports below Windows' dynamic range (49152+): on some
        # runners every dynamic port the OS hands out for UDP is reserved for
        # TCP (6 Dec: 50 tries in a row failed on windows-latest).
        rng = random.Random()
        for i in range(100):
            self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                self.udp.bind(("127.0.0.1", 0 if i % 2 == 0 else rng.randrange(20000, 40000)))
            except OSError:
                self.udp.close()
                continue
            self.port = self.udp.getsockname()[1]
            self.tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                self.tcp.bind(("127.0.0.1", self.port))
                break
            except OSError:
                self.tcp.close()
                self.udp.close()
        else:
            raise OSError("no port free for both UDP and TCP")
        self.tcp.listen(1)
        self.got_account = None
        threading.Thread(target=self._udp, daemon=True).start()
        threading.Thread(target=self._tcp, daemon=True).start()

    def _udp(self):
        data, addr = self.udp.recvfrom(64)
        if data == b"SRC3\x00":
            self.udp.sendto(b"RES3", addr)

    def _tcp(self):
        conn, _ = self.tcp.accept()
        with conn:
            buf = b""
            while b"\r\n\r\n" not in buf:
                buf += conn.recv(4096)
            head, body = buf.split(b"\r\n\r\n", 1)
            length = int(regist.parse_headers(head.decode())["Content-Length"])
            while len(body) < length:
                body += conn.recv(4096)
            # Console side: recover the ambassador from the aeropause, as the PS5 would.
            aero = body[0x191:0x199] + body[0xC7:0xCF]
            wb = (-0x2D) & 0xFF
            amb = bytes((((aero[i] - wb - i) & 0xFF) ^ regist.PS5_KEYS_1[i * 0x20 + 8]) for i in range(16))
            crypt = regist.init_regist(amb, 1, self.pin)
            inner = crypt.decrypt(body[regist.INNER_HEADER_OFF:]).decode("latin-1")
            self.got_account = regist.parse_headers(inner).get("Np-AccountId")
            # A wrong code means the console can't decrypt the request: it refuses.
            if self.reply_code != 200 or not inner.startswith("Client-Type: "):
                conn.sendall(f"HTTP/1.1 403 Forbidden\r\nRP-Application-Reason: 80108b09\r\n\r\n".encode())
                return
            reply = crypt.encrypt(
                b"PS5-Mac: a1b2c3d4e5f6\r\nPS5-RegistKey: 3561623763333261\r\nRP-KeyType: 2\r\n"
                b"RP-Key: 00112233445566778899aabbccddeeff\r\nPS5-Nickname: PS5-321\r\n"
            )
            conn.sendall(f"HTTP/1.1 200 OK\r\nContent-Length: {len(reply)}\r\n\r\n".encode() + reply)


def test_full_pairing_against_fake_console(monkeypatch):
    ps5 = FakePS5(pin=12345678)
    monkeypatch.setattr(regist, "REGIST_PORT", ps5.port)
    r = regist.register("127.0.0.1", "12345678", "KgAAAAAAAAA=")
    assert ps5.got_account == "KgAAAAAAAAA="  # the console could decrypt our account ID
    assert r.nickname == "PS5-321" and r.regist_key.startswith(b"5ab7c32a")


def test_wrong_code_gives_a_readable_error(monkeypatch):
    ps5 = FakePS5(pin=12345678, reply_code=403)
    monkeypatch.setattr(regist, "REGIST_PORT", ps5.port)
    with pytest.raises(regist.RegistError, match="wrong or expired code"):
        regist.register("127.0.0.1", "87654321", "KgAAAAAAAAA=")
