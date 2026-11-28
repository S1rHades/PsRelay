"""PS5 Remote Play pairing ("registration"), so PSRelay can pair a console
without opening chiaki-ng's window.

A direct port of chiaki-ng 1.10.1's local (non-PSN) PS5 path:
lib/src/regist.c (request format, search, response parsing) and
lib/src/rpcrypt.c (chiaki_rpcrypt_init_regist, chiaki_rpcrypt_aeropause,
AES-128-CFB with an HMAC-SHA256 IV). The key tables are generated from
chiaki-ng's source (see _rpkeys.py). tests/test_regist.py compares this port
byte for byte with chiaki-ng's own C code.

Flow (all on the home network, port 9295):
  1. UDP "SRC3" -> console answers "RES3"      (console is on the Link Device screen)
  2. TCP POST /sie/ps5/rp/sess/rgst with an encrypted payload
     (the 8-digit code is mixed into the AES key; the PSN account ID is inside)
  3. 200 + encrypted body -> PS5-RegistKey, RP-Key, PS5-Mac, PS5-Nickname
The result is then saved where chiaki-ng looks for registered consoles.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import socket
import time
from dataclasses import dataclass

from ._rpkeys import HMAC_KEY_PS5, PS5_KEYS_0, PS5_KEYS_1

REGIST_PORT = 9295
TARGET_PS5_1 = 1000100  # chiaki-ng CHIAKI_TARGET_PS5_1, what its dialog uses for PS5
CLIENT_TYPE = "dabfa2ec873de5839bee8d3f4c0239c4282c07c25c6077a2931afcf0adc0d34f"
INNER_HEADER_OFF = 0x1E0
SEARCH_TIMEOUT_S = 3.0
SEARCH_REQUEST_SLEEP_S = 0.1
RESPONSE_TIMEOUT_S = 3.0
LOCAL_ADDR = "10.0.2.15"  # chiaki-ng sends this placeholder too


class RegistError(Exception):
    """A message that can be shown to the user as-is."""


# ---------------------------------------------------------------------------
# rpcrypt (PS5)
# ---------------------------------------------------------------------------
@dataclass
class RPCrypt:
    bright: bytes  # AES-128 key
    ambassador: bytes  # 16 random bytes, also feeds the IV

    def _iv(self, counter: int) -> bytes:
        msg = self.ambassador + counter.to_bytes(8, "big")
        return hmac.new(HMAC_KEY_PS5, msg, hashlib.sha256).digest()[:16]

    def _cipher(self, counter: int):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

        try:  # newer cryptography moved CFB to "decrepit"; older ones only have it here
            from cryptography.hazmat.decrepit.ciphers.modes import CFB
        except ImportError:
            from cryptography.hazmat.primitives.ciphers.modes import CFB
        return Cipher(algorithms.AES(self.bright), CFB(self._iv(counter)))

    def encrypt(self, data: bytes, counter: int = 0) -> bytes:
        e = self._cipher(counter).encryptor()
        return e.update(data) + e.finalize()

    def decrypt(self, data: bytes, counter: int = 0) -> bytes:
        d = self._cipher(counter).decryptor()
        return d.update(data) + d.finalize()


def init_regist(ambassador: bytes, key_0_off: int, pin: int) -> RPCrypt:
    """chiaki_rpcrypt_init_regist, PS5."""
    if key_0_off >= 0x20:
        raise ValueError("key_0_off")
    bright = bytearray(PS5_KEYS_0[i * 0x20 + key_0_off] for i in range(16))
    bright[0xC] ^= (pin >> 0x18) & 0xFF
    bright[0xD] ^= (pin >> 0x10) & 0xFF
    bright[0xE] ^= (pin >> 0x08) & 0xFF
    bright[0xF] ^= pin & 0xFF
    return RPCrypt(bytes(bright), bytes(ambassador))


def aeropause(ambassador: bytes, key_1_off: int) -> bytes:
    """chiaki_rpcrypt_aeropause, PS5 (wurzelbert = -0x2d)."""
    wurzelbert = (-0x2D) & 0xFF
    return bytes(((ambassador[i] ^ PS5_KEYS_1[i * 0x20 + key_1_off]) + wurzelbert + i) & 0xFF for i in range(16))


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------
def build_payload(ambassador: bytes, pin: int, account_id: bytes) -> tuple[bytes, RPCrypt]:
    """chiaki_regist_request_payload_format for a PS5 with an account ID."""
    if len(account_id) != 8:
        raise RegistError("The PSN account ID must be 8 bytes. Sign in to PSN again.")
    buf = bytearray(b"A" * INNER_HEADER_OFF)  # "can be random"
    key_0_off = buf[0x18D] & 0x1F
    key_1_off = buf[0] >> 3
    crypt = init_regist(ambassador, key_0_off, pin)
    aero = aeropause(crypt.ambassador, key_1_off)
    buf[0xC7:0xCF] = aero[8:16]
    buf[0x191:0x199] = aero[0:8]
    inner = f"Client-Type: {CLIENT_TYPE}\r\nNp-AccountId: {base64.b64encode(account_id).decode()}\r\n".encode()
    return bytes(buf) + crypt.encrypt(inner, 0), crypt


def build_header(payload_size: int) -> bytes:
    """request_head_fmt + RP-Version, PS5. The stray ' HTTP/1.1' line is chiaki-ng's, kept as-is."""
    return (
        "POST /sie/ps5/rp/sess/rgst HTTP/1.1\r\n HTTP/1.1\r\n"
        f"HOST: {LOCAL_ADDR}\r\n"
        "User-Agent: remoteplay Windows\r\n"
        "Connection: close\r\n"
        f"Content-Length: {payload_size}\r\n"
        "RP-Version: 1.0\r\n"
        "\r\n"
    ).encode()


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------
@dataclass
class Registered:
    nickname: str
    regist_key: bytes  # 16 bytes, zero-padded (what chiaki-ng stores as rp_regist_key)
    rp_key: bytes  # 16 bytes
    rp_key_type: int
    mac: bytes  # 6 bytes
    ap_ssid: str = ""
    ap_bssid: str = ""
    ap_key: str = ""
    ap_name: str = ""
    target: int = TARGET_PS5_1


def parse_headers(text: str) -> dict[str, str]:
    out = {}
    for line in text.split("\r\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _hex(value: str, size: int | None) -> bytes | None:
    try:
        b = bytes.fromhex(value)
    except ValueError:
        return None
    if size is not None and len(b) != size:
        return None
    return b


def parse_response_payload(text: str) -> Registered:
    """regist_parse_response_payload, PS5."""
    h = parse_headers(text)
    rk = _hex(h.get("PS5-RegistKey", ""), None)
    key = _hex(h.get("RP-Key", ""), 16)
    mac = _hex(h.get("PS5-Mac", ""), 6)
    if not rk or len(rk) > 16 or key is None or mac is None:
        raise RegistError("The PS5 answered, but its reply was incomplete. Try pairing again.")
    try:
        key_type = int(h.get("RP-KeyType", "0"), 0)
    except ValueError:
        key_type = 0
    return Registered(
        nickname=h.get("PS5-Nickname", ""),
        regist_key=rk + bytes(16 - len(rk)),
        rp_key=key,
        rp_key_type=key_type,
        mac=mac,
        ap_ssid=h.get("AP-Ssid", ""),
        ap_bssid=h.get("AP-Bssid", ""),
        ap_key=h.get("AP-Key", ""),
        ap_name=h.get("AP-Name", ""),
    )


# RP-Application-Reason codes from chiaki-ng lib/include/chiaki/session.h,
# worded for people.
REASONS = {
    0x80108B09: "Pairing failed, most likely a wrong or expired code. Get a new code on the PS5 (Link Device) and try again.",
    0x80108B02: "The PS5 didn't accept your PSN account. Sign out of PSN in PSRelay, sign in again, then retry.",
    0x80108B10: "Remote Play is already in use on this PS5. Close the other Remote Play session, then try again.",
    0x80108B15: "Remote Play crashed on the PS5. Restart the console, then try again.",
    0x80108B11: "This PS5's Remote Play version isn't supported. Update the console's system software.",
}


def _reason_text(reason: str | None) -> str:
    try:
        code = int(reason or "", 16)
    except ValueError:
        code = None
    if code in REASONS:
        return REASONS[code]
    suffix = f" (code {reason})" if reason else ""
    return f"The PS5 refused the pairing{suffix}. Check the code on the PS5 is still showing and try again."


# ---------------------------------------------------------------------------
# Network
# ---------------------------------------------------------------------------
def search(host: str, timeout: float = SEARCH_TIMEOUT_S) -> None:
    """UDP SRC3 -> RES3. Fails if the PS5 isn't on its Link Device screen."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((host, REGIST_PORT))
        s.send(b"SRC3\x00")
        end = time.monotonic() + timeout
        while True:
            left = end - time.monotonic()
            if left <= 0:
                raise RegistError("The PS5 didn't answer. Keep its Link Device screen (with the code) open, then try again.")
            s.settimeout(left)
            try:
                data = s.recv(0x100)
            except socket.timeout:
                continue
            except ConnectionResetError:  # Windows: ICMP port unreachable
                raise RegistError("The PS5 refused the pairing search. Keep its Link Device screen (with the code) open while pairing.") from None
            if data.startswith(b"RES3"):
                return
    finally:
        s.close()


def _recv_response(sock: socket.socket) -> tuple[int, dict[str, str], bytes]:
    sock.settimeout(RESPONSE_TIMEOUT_S)
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(1500)
        if not chunk:
            raise RegistError("The PS5 closed the connection during pairing. Try again.")
        buf += chunk
        if len(buf) > 1500:
            raise RegistError("The PS5 sent an unexpected reply. Try again.")
    head, body = buf.split(b"\r\n\r\n", 1)
    lines = head.decode("latin-1").split("\r\n")
    try:
        code = int(lines[0].split()[1])
    except (IndexError, ValueError):
        raise RegistError("The PS5 sent an unexpected reply. Try again.") from None
    headers = parse_headers("\r\n".join(lines[1:]))
    if code != 200:
        return code, headers, b""
    length = int(headers.get("Content-Length", "0") or 0)
    if not length:
        raise RegistError("The PS5's reply was empty. Try again.")
    deadline = time.monotonic() + RESPONSE_TIMEOUT_S
    while len(body) < length:
        if time.monotonic() > deadline:
            raise RegistError("The PS5 stopped answering during pairing. Try again.")
        chunk = sock.recv(length - len(body))
        if not chunk:
            break
        body += chunk
    return code, headers, body[:length]


def register(host: str, pin: str | int, account_id_b64: str) -> Registered:
    """Pair with a PS5 on the local network. Raises RegistError with a readable message."""
    try:
        account_id = base64.b64decode(account_id_b64, validate=True)
    except Exception:
        raise RegistError("Your PSN account ID is invalid. Sign in to PSN again.") from None
    pin_i = int(str(pin))
    ambassador = os.urandom(16)
    payload, crypt = build_payload(ambassador, pin_i, account_id)
    header = build_header(len(payload))

    search(host)
    time.sleep(SEARCH_REQUEST_SLEEP_S)  # consoles don't accept the request immediately
    try:
        sock = socket.create_connection((host, REGIST_PORT), timeout=RESPONSE_TIMEOUT_S)
    except OSError:
        raise RegistError("Couldn't connect to the PS5 to pair. Check it's on the same network.") from None
    with sock:
        sock.sendall(header)
        sock.sendall(payload)
        code, headers, body = _recv_response(sock)
    if code != 200:
        raise RegistError(_reason_text(headers.get("RP-Application-Reason")))
    text = crypt.decrypt(body, 0).decode("latin-1")
    return parse_response_payload(text)
