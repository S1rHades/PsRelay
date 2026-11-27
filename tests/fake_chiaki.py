"""Stand-in for chiaki.exe used by the integration tests and for manual soak tests.

  python fake_chiaki.py stream <nickname> <host> --counter FILE
                        [--stall-after S] [--crash-after S] [--mbps N]

It simulates received video by advancing a byte counter in FILE at the given
rate (what the adapter counter does during a real stream), stops advancing it
after --stall-after, and exits with code 3 after --crash-after.
"""

import argparse
import os
import sys
import time


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd")
    p.add_argument("nickname", nargs="?")
    p.add_argument("host", nargs="?")
    p.add_argument("--counter")
    p.add_argument("--stall-after", type=float, default=None)
    p.add_argument("--crash-after", type=float, default=None)
    p.add_argument("--mbps", type=float, default=20)
    a, _ = p.parse_known_args()
    if a.cmd == "list":
        print("PS5-FAKE")
        return 0
    print(f"[I] fake session to {a.host} ({a.nickname})", flush=True)
    start = last = time.monotonic()
    total = 0.0
    while True:
        now = time.monotonic()
        t = now - start
        if a.crash_after is not None and t >= a.crash_after:
            print("[E] simulated crash", flush=True)
            return 3
        if a.stall_after is None or t < a.stall_after:
            total += a.mbps * 1e6 / 8 * (now - last)
        last = now
        if a.counter:
            tmp = a.counter + ".tmp"
            with open(tmp, "w") as f:
                f.write(str(int(total)))
            os.replace(tmp, a.counter)
        time.sleep(0.05)


if __name__ == "__main__":
    sys.exit(main())
