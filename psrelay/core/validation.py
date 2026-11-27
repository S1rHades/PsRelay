"""Forgiving input parsing (Postel's Law): accept messy input, store clean values.

Every parser returns (value, error). `error` is a short, human message suitable
for showing directly under the input field; `value` is None when it fails.
"""

from __future__ import annotations

import ipaddress
import re

_HOSTNAME_LABEL = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$")


def parse_host(raw: str) -> tuple[str | None, str | None]:
    """Accept '192.168.1.20', ' 192.168.001.020 ', 'http://ps5.local:9295/', 'PS5-123'."""
    if raw is None:
        return None, "Enter your console's IP address."
    text = raw.strip()
    text = re.sub(r"^[a-z]+://", "", text, flags=re.IGNORECASE)
    text = text.split("/", 1)[0]
    # Drop a trailing :port, but leave IPv6 literals alone.
    if text.count(":") == 1:
        text = text.split(":", 1)[0]
    text = text.strip("[] ")
    if not text:
        return None, "Enter your console's IP address."

    # Leading zeros ("192.168.001.020") are rejected by ipaddress; normalise them.
    if re.fullmatch(r"[0-9.]+", text):
        parts = text.split(".")
        if len(parts) != 4 or any(p == "" for p in parts):
            return None, "An IP address has four numbers, like 192.168.1.20."
        try:
            nums = [int(p) for p in parts]
        except ValueError:
            return None, "That IP address has a typo in it."
        if any(n > 255 for n in nums):
            return None, "Each part of an IP address must be 0 to 255."
        ip = ipaddress.IPv4Address(".".join(str(n) for n in nums))
        if ip.is_unspecified or ip.is_multicast:
            return None, "That address can't belong to a console."
        return str(ip), None

    try:
        return str(ipaddress.IPv6Address(text)), None
    except ValueError:
        pass

    labels = text.rstrip(".").split(".")
    if all(_HOSTNAME_LABEL.match(label) for label in labels):
        return text.rstrip(".").lower(), None
    return None, "That doesn't look like an IP address or hostname."


def parse_pin(raw: str) -> tuple[str | None, str | None]:
    """Remote Play PINs are 8 digits. Accept '1234 5678', '1234-5678', full-width digits."""
    if raw is None:
        return None, "Enter the 8-digit PIN shown on your PS5."
    digits = "".join(ch for ch in raw if ch.isdigit())
    # Normalise full-width / other unicode digits to ASCII.
    digits = "".join(str(int(ch)) for ch in digits)
    if len(digits) == 0:
        return None, "Enter the 8-digit PIN shown on your PS5."
    if len(digits) != 8:
        return None, f"The PIN has 8 digits; you entered {len(digits)}."
    return digits, None


MTU_MIN, MTU_MAX = 576, 1500


def parse_mtu(raw) -> tuple[int | None, str | None]:
    if raw in (None, "", "auto", "Auto"):
        return None, None  # None = leave the system MTU alone
    try:
        value = int(str(raw).strip())
    except ValueError:
        return None, "MTU must be a number, like 1450."
    if not MTU_MIN <= value <= MTU_MAX:
        return None, f"MTU must be between {MTU_MIN} and {MTU_MAX}."
    return value, None


def clamp(value, low, high, default):
    try:
        v = type(default)(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, v))
