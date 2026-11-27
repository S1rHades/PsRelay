"""Real subprocess + real probes + real kill: the watchdog against fake_chiaki.py."""

import sys
import time
from pathlib import Path

from psrelay.core.config import WatchdogSettings
from psrelay.core.runner import ChiakiProcess, kill_tree
from psrelay.core.watchdog import State, Watchdog

FAKE = Path(__file__).with_name("fake_chiaki.py")


def drive(wd, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        wd.tick()
        time.sleep(0.25)


def test_real_process_stall_is_detected_and_relaunched(tmp_path):
    launches = []

    def launch():
        # First run stalls after 2s; the relaunch streams normally.
        extra = ["--stall-after", "2"] if not launches else []
        p = ChiakiProcess([sys.executable, str(FAKE), "stream", "PS5-FAKE", "127.0.0.1", *extra], tmp_path / "log.txt", False)
        launches.append(p)
        return p

    wd = Watchdog(
        WatchdogSettings(stall_timeout_s=2, handshake_timeout_s=10, stall_min_kbps=300),
        launch,
        kill_tree,
    )
    wd.start()
    try:
        drive(wd, 3)
        assert wd.status.state == State.STREAMING
        assert wd.status.inbound_kbps > 1000
        drive(wd, 7)
        assert len(launches) >= 2, wd.status.history
        assert launches[0].poll() is not None  # the stalled process really was killed
        assert wd.status.state == State.STREAMING, wd.status.history
    finally:
        wd.stop_by_user()
    assert launches[-1].proc.wait(timeout=5) is not None
    assert "fake session" in (tmp_path / "log.txt").read_text()


def test_real_crash_is_relaunched(tmp_path):
    launches = []

    def launch():
        extra = ["--crash-after", "1.5"] if not launches else []
        p = ChiakiProcess([sys.executable, str(FAKE), "stream", "PS5-FAKE", "127.0.0.1", *extra], tmp_path / "log.txt", False)
        launches.append(p)
        return p

    wd = Watchdog(WatchdogSettings(), launch, kill_tree)
    wd.start()
    try:
        drive(wd, 7)
        assert launches[0].poll() == 3
        assert len(launches) == 2 and wd.status.state == State.STREAMING, wd.status.history
    finally:
        wd.stop_by_user()
