"""Is this PC's own internet connection losing packets? (v1.86)

7 Dec, 20:00-20:15: the user's internet line lost 6-11% of its packets, to
anywhere, and the watchdog reconnected 5 times in about 4 minutes into it.
Each try failed; none of it was the PS5's fault, and nothing said so.

Before a reconnect, PSRelay now sends small DNS queries (the root zone's
name servers, a few dozen bytes each) to two public resolvers, 1.1.1.1 and
8.8.8.8, ten a second for 5 s, and counts the answers. Plain UDP, like the
stream, so it needs no admin rights and works on Windows and Android TV alike
(Android's PsrLineCheck.kt does the same). When 5% or more go unanswered the
user is told their internet is losing packets, and the reconnect waits
longer, checking again before each try.

A resolver that answers nothing at all is left out (a network that blocks
it, not loss); when neither answers, the check can't tell and reconnecting
goes ahead as before.
"""

from __future__ import annotations

import random
import socket
import struct
import time

SERVERS = ("1.1.1.1", "8.8.8.8")
PROBES = 50  # queries in all, alternating servers
INTERVAL_S = 0.1  # between queries: 5 s in all
REPLY_WAIT_S = 1.0  # after the last query
LOSS_PCT = 5.0  # this much unanswered or more: the line is losing packets
# The watchdog's waits while the line is lossy (each further check waits longer).
WAITS_S = (15.0, 30.0, 60.0)


def query(qid: int) -> bytes:
    """A DNS query for the root zone's name servers (". NS"), recursion asked."""
    return struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + b"\x00" + struct.pack(">HH", 2, 1)


def verdict(sent: dict[str, int], got: dict[str, int]) -> float | None:
    """Loss in percent over the servers that answered at all (None: none did)."""
    used = [s for s in sent if got.get(s, 0) > 0]
    n = sum(sent[s] for s in used)
    if not n:
        return None
    lost = n - sum(min(got[s], sent[s]) for s in used)
    return round(100.0 * lost / n, 1)


def lossy(pct: float | None) -> bool:
    return pct is not None and pct >= LOSS_PCT


def measure(servers=SERVERS, probes: int = PROBES, interval: float = INTERVAL_S,
            reply_wait: float = REPLY_WAIT_S, port: int = 53) -> float | None:
    """Send the queries and return the loss in percent (None: can't tell)."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    except OSError:
        return None
    sent = {s: 0 for s in servers}
    got = {s: 0 for s in servers}
    base = random.randrange(0, 0x10000 - probes)
    pending: dict[int, str] = {}
    answered: set[int] = set()
    try:
        sock.setblocking(False)
        start = time.monotonic()
        for i in range(probes):
            server = servers[i % len(servers)]
            qid = base + i
            try:
                sock.sendto(query(qid), (server, port))
                sent[server] += 1
                pending[qid] = server
            except OSError:
                pass  # no route at all: counts as not sent
            _drain(sock, pending, answered, got, start + (i + 1) * interval)
        _drain(sock, pending, answered, got, time.monotonic() + reply_wait)
    finally:
        sock.close()
    return verdict(sent, got)


def _drain(sock, pending, answered, got, until: float) -> None:
    import select

    while True:
        left = until - time.monotonic()
        if left <= 0:
            return
        try:
            ready, _, _ = select.select([sock], [], [], left)
        except (OSError, ValueError):
            return
        if not ready:
            return
        try:
            data, _ = sock.recvfrom(2048)
        except OSError:
            continue  # e.g. Windows' "port unreachable" on a UDP socket
        if len(data) < 2:
            continue
        qid = struct.unpack(">H", data[:2])[0]
        server = pending.get(qid)
        if server is not None and qid not in answered:
            answered.add(qid)
            got[server] += 1


def message(pct: float, wait_s: float) -> str:
    return (f"Your internet connection is losing packets ({pct:g}% lost on the way to the internet, "
            f"not just to your PS5), so reconnecting now would likely fail. Checking again in {wait_s:g}s")
