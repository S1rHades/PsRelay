"""Stand-in for chiaki.exe used by the integration test and for manual soak tests.

  python fake_chiaki.py stream <nickname> <host> [--stall-after S] [--crash-after S] [--mbps N]

It "receives" data by reading from a local socket pair at the requested rate,
which moves the process I/O counters exactly the way real UDP video does.
"""

import argparse
import os
import socket
import sys
import time


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd")
    p.add_argument("nickname", nargs="?")
    p.add_argument("host", nargs="?")
    p.add_argument("--stall-after", type=float, default=None)
    p.add_argument("--crash-after", type=float, default=None)
    p.add_argument("--mbps", type=float, default=20)
    a, _ = p.parse_known_args()
    if a.cmd == "list":
        print("PS5-FAKE")
        return 0
    tx, rx = socket.socketpair()
    rx.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    chunk = b"\0" * 32768
    per_tick = int(a.mbps * 1e6 / 8 / 100)
    start = time.monotonic()
    print(f"[I] fake session to {a.host} ({a.nickname})", flush=True)
    while True:
        t = time.monotonic() - start
        if a.crash_after is not None and t >= a.crash_after:
            print("[E] simulated crash", flush=True)
            return 3
        if a.stall_after is None or t < a.stall_after:
            sent = 0
            while sent < per_tick:
                n = tx.send(chunk[: min(len(chunk), per_tick - sent)])
                got = 0
                while got < n:
                    # Linux only counts read() in read_chars, so use os.read there.
                    # On Windows use a real recv: CI then proves the Windows I/O
                    # counters really do see socket traffic, as the watchdog assumes.
                    got += len(rx.recv(n - got) if os.name == "nt" else os.read(rx.fileno(), n - got))
                sent += n
        time.sleep(0.01)


if __name__ == "__main__":
    sys.exit(main())
