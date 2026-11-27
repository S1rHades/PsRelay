"""Real subprocess, real log pump, real kill_tree: the watchdog against fake_chiaki.py.

The traffic signal comes from a counter file the fake advances, standing in
for the adapter counter (CI can't generate real LAN traffic).
"""

import sys
import time
from pathlib import Path

from psrelay.core.config import WatchdogSettings
from psrelay.core.probes import AdapterTraffic
from psrelay.core.runner import ChiakiProcess, kill_tree
from psrelay.core.watchdog import State, Watchdog

FAKE = Path(__file__).with_name("fake_chiaki.py")


def counter_reader(path: Path):
    def read():
        try:
            return int(path.read_text() or 0)
        except (OSError, ValueError):
            return None  # mid-replace on Windows; the watchdog skips this sample

    return read


def launcher(tmp_path, first_extra):
    launches = []

    def launch():
        counter = tmp_path / f"counter-{len(launches)}.txt"
        extra = first_extra if not launches else []
        cmd = [sys.executable, str(FAKE), "stream", "PS5-FAKE", "127.0.0.1", "--counter", str(counter), *extra]
        p = ChiakiProcess(cmd, tmp_path / "log.txt", False, counter_reader(counter))
        launches.append(p)
        return p

    return launch, launches


def drive(wd, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        wd.tick()
        time.sleep(0.25)


def until(wd, state, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        wd.tick()
        if wd.status.state == state:
            return True
        time.sleep(0.25)
    return False


def test_real_process_stall_is_detected_and_relaunched(tmp_path):
    launch, launches = launcher(tmp_path, ["--stall-after", "2"])
    wd = Watchdog(WatchdogSettings(stall_timeout_s=2, handshake_timeout_s=10, stall_min_kbps=300), launch, kill_tree)
    wd.start()
    try:
        assert until(wd, State.STREAMING, 5), wd.status.history
        assert wd.status.inbound_kbps > 1000
        assert until(wd, State.RECOVERING, 8), wd.status.history
        assert until(wd, State.STREAMING, 10), wd.status.history
        assert len(launches) == 2
        assert launches[0].poll() is not None  # the stalled process really was killed
    finally:
        wd.stop_by_user()
    launches[-1].proc.wait(timeout=5)
    assert "fake session" in (tmp_path / "log.txt").read_text()


def test_real_crash_is_relaunched(tmp_path):
    launch, launches = launcher(tmp_path, ["--crash-after", "1.5"])
    wd = Watchdog(WatchdogSettings(), launch, kill_tree)
    wd.start()
    try:
        assert until(wd, State.RECOVERING, 6), wd.status.history
        assert launches[0].poll() == 3
        assert until(wd, State.STREAMING, 10), wd.status.history
        assert len(launches) == 2
    finally:
        wd.stop_by_user()


def test_adapter_traffic_reads_a_counter():
    t = AdapterTraffic("127.0.0.1")
    first = t()
    assert isinstance(first, int) and first >= 0
