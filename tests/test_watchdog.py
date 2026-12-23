"""Watchdog behaviour, driven with a fake clock and a scripted fake process."""

from psrelay.core.config import WatchdogSettings
from psrelay.core.watchdog import State, Watchdog

KB = 1000 // 8  # bytes per kilobit


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeChiaki:
    """rate_kbps(t) scripts the inbound data rate; exit_at / hang_from script faults."""

    def __init__(self, clock, rate_kbps, exit_at=None, exit_code=1, hang_from=None):
        self.clock, self.rate, self.exit_at, self.code, self.hang_from = clock, rate_kbps, exit_at, exit_code, hang_from
        self.start = clock()
        self.bytes = 0.0
        self.last = clock()
        self.killed = False

    def poll(self):
        if self.killed:
            return -9
        if self.exit_at is not None and self.clock() - self.start >= self.exit_at:
            return self.code
        return None

    def inbound_bytes(self):
        now = self.clock()
        self.bytes += self.rate(now - self.start) * KB * (now - self.last)
        self.last = now
        return int(self.bytes)

    def is_hung(self):
        return self.hang_from is not None and self.clock() - self.start >= self.hang_from


def run(wd, clock, seconds, step=0.5):
    end = clock.t + seconds
    while clock.t < end:
        clock.t += step
        wd.tick()


def make(scripts, **cfg):
    clock = Clock()
    launched, states = [], []
    queue = list(scripts)

    def launch():
        p = FakeChiaki(clock, **queue.pop(0)) if queue else FakeChiaki(clock, rate_kbps=lambda t: 30000)
        launched.append(p)
        return p

    def kill(p):
        p.killed = True

    wd = Watchdog(WatchdogSettings(**cfg), launch, kill, on_change=lambda s: states.append(s.state), clock=clock)
    return wd, clock, launched, states


def test_healthy_stream_reaches_streaming_and_stays():
    wd, clock, launched, states = make([dict(rate_kbps=lambda t: 30000)])
    wd.start()
    run(wd, clock, 60)
    assert wd.status.state == State.STREAMING
    assert len(launched) == 1
    assert 25000 < wd.status.inbound_kbps < 35000


def test_udp_stall_triggers_clean_reconnect():
    # Streams for 10s, then data stops (Wi-Fi drop). Second launch is healthy.
    wd, clock, launched, states = make([dict(rate_kbps=lambda t: 30000 if t < 10 else 0)], stall_timeout_s=4)
    wd.start()
    run(wd, clock, 30)
    assert launched[0].killed
    assert len(launched) == 2
    assert State.RECOVERING in states
    assert wd.status.state == State.STREAMING
    assert wd.status.recoveries == 1


def test_no_video_while_the_ps5_blocks_its_picture_is_not_a_stall():
    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 30000 if t < 10 else 0)], stall_timeout_s=4)
    wd.start()
    launched[0].blocked = True
    run(wd, clock, 60)
    assert len(launched) == 1 and wd.status.state == State.STREAMING
    launched[0].blocked = False  # allowed again and still nothing: a stall
    run(wd, clock, 10)
    assert launched[0].killed


def test_brief_dip_shorter_than_timeout_is_ignored():
    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 0 if 10 <= t < 12 else 30000)], stall_timeout_s=4)
    wd.start()
    run(wd, clock, 30)
    assert len(launched) == 1 and wd.status.state == State.STREAMING


def test_crash_restarts_but_clean_exit_does_not():
    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 30000, exit_at=8, exit_code=3)])
    wd.start()
    run(wd, clock, 20)
    assert len(launched) == 2 and wd.status.state == State.STREAMING

    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 30000, exit_at=8, exit_code=0)])
    wd.start()
    run(wd, clock, 20)
    assert len(launched) == 1 and wd.status.state == State.STOPPED


def test_hung_window_is_killed_and_restarted():
    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 30000, hang_from=10)], hang_timeout_s=5)
    wd.start()
    run(wd, clock, 30)
    assert launched[0].killed and len(launched) == 2


def test_handshake_timeout_when_console_never_answers():
    dead = dict(rate_kbps=lambda t: 0)
    wd, clock, launched, _ = make([dead] * 10, handshake_timeout_s=10, max_recoveries=2)
    wd.start()
    run(wd, clock, 120)
    assert wd.status.state == State.FAILED
    assert len(launched) == 3  # first try + 2 recoveries, then give up
    assert "Gave up" in wd.status.reason


def test_backoff_grows():
    dead = dict(rate_kbps=lambda t: 0, exit_at=1, exit_code=1)
    wd, clock, launched, _ = make([dead] * 10, max_recoveries=3)
    wd.start()
    times = []
    orig = wd._launch

    def timed():
        times.append(clock.t)
        return orig()

    wd._launch = timed
    run(wd, clock, 60, step=0.25)
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert all(later > earlier for earlier, later in zip(gaps, gaps[1:]))


def test_user_stop_kills_and_never_restarts():
    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 30000)])
    wd.start()
    run(wd, clock, 10)
    wd.stop_by_user()
    run(wd, clock, 30)
    assert launched[0].killed and len(launched) == 1 and wd.status.state == State.STOPPED


def test_launch_failure_reports_failed():
    def boom():
        raise FileNotFoundError("chiaki.exe")

    wd = Watchdog(WatchdogSettings(), boom, lambda p: None)
    wd.start()
    assert wd.status.state == State.FAILED and "chiaki.exe" in wd.status.reason


def test_retry_now_skips_the_backoff_and_reports_countdown():
    wd, clock, launched, _ = make([dict(rate_kbps=lambda t: 0, exit_at=1, exit_code=1)] * 3 + [dict(rate_kbps=lambda t: 30000)], max_recoveries=5)
    wd.start()
    run(wd, clock, 1.5)
    run(wd, clock, 2.5)  # second crash: backoff is now 2 s
    assert wd.status.state == State.RECOVERING
    wd.tick()
    assert wd.status.as_dict()["retry_in"] > 0
    n = len(launched)
    wd.retry_now()
    wd.tick()
    assert len(launched) == n + 1  # relaunched immediately, no waiting


class _Signal:
    """A running engine that says (or doesn't) when the video started, with busy background traffic."""

    def __init__(self, started=False, saw_output=True):
        self.video_started, self.saw_output, self.bytes = started, saw_output, 0

    def poll(self):
        return None

    def inbound_bytes(self):
        self.bytes += 10_000_000  # lots of unrelated traffic on every adapter
        return self.bytes

    def is_hung(self):
        return False


def _wd(handle, clock, **kw):
    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import Watchdog

    return Watchdog(WatchdogSettings(handshake_timeout_s=30), launch=lambda: handle, kill=lambda h: None, clock=clock, **kw)


def test_through_psn_background_traffic_is_not_a_stream():
    from psrelay.core.watchdog import State

    t = [0.0]
    h = _Signal()
    wd = _wd(h, lambda: t[0], video_signal_only=True)
    wd.start()
    for _ in range(20):
        t[0] += 0.5
        wd.tick()
    assert wd.status.state == State.STARTING  # v1.14 wrongly said "streaming" here
    h.video_started = True
    t[0] += 0.5
    wd.tick()
    assert wd.status.state == State.STREAMING


def test_through_psn_engine_without_a_log_is_trusted_not_killed():
    from psrelay.core.watchdog import State

    t = [0.0]
    wd = _wd(_Signal(saw_output=False), lambda: t[0], video_signal_only=True)
    wd.start()
    for _ in range(70):
        t[0] += 0.5
        wd.tick()
    assert wd.status.state == State.STREAMING and wd.status.recoveries == 0


def test_engine_exiting_cleanly_during_a_graceful_stop_is_not_read_as_stream_end():
    """PSRelay asks the engine to quit and waits; it exits 0. The watchdog must not
    tick in the middle of that and report "Stream ended" (a mid-reconnect summary)."""
    wd, clock, launched, states = make([dict(rate_kbps=lambda t: 30000)])
    wd.start()
    run(wd, clock, 5)
    assert wd.status.state == State.STREAMING
    old = wd.handle
    old, wd.handle = wd.handle, None  # what Runner.reconnect now does before kill_tree
    old.exit_at, old.code = 0, 0      # the engine has quit cleanly
    run(wd, clock, 3)                 # ... while kill_tree is still waiting
    assert State.STOPPED not in states and State.RECOVERING not in states
    wd.start()
    run(wd, clock, 5)
    assert wd.status.state == State.STREAMING and len(launched) == 2


def test_restarting_during_back_off_never_leaves_an_engine_running():
    wd, clock, launched, states = make([dict(rate_kbps=lambda t: 30000, exit_at=2, exit_code=1)])
    wd.start()
    run(wd, clock, 2.5)
    assert wd.status.state == State.RECOVERING
    run(wd, clock, 1.5)               # the back-off relaunch has spawned engine #2
    wd.start()                        # ... and the user presses Reconnect
    assert len(launched) == 3
    assert launched[1].killed and not launched[2].killed and wd.handle is launched[2]


def test_stop_by_user_detaches_before_killing():
    seen = []
    wd, clock, launched, states = make([dict(rate_kbps=lambda t: 30000)])
    wd._kill = lambda p: seen.append(wd.handle)  # what the watchdog holds during the kill
    wd.start()
    run(wd, clock, 3)
    wd.stop_by_user()
    assert seen == [None] and wd.status.state == State.STOPPED


def test_end_while_an_engine_is_starting_never_leaves_it_running():
    """End pressed while a reconnect is launching a new engine (PSN can take seconds)."""
    import threading
    from psrelay.core.config import WatchdogSettings

    started = threading.Event()
    release = threading.Event()
    killed, launched = [], []

    class P:
        def poll(self): return None
        def inbound_bytes(self): return None
        def is_hung(self): return False

    def slow_launch():
        started.set()
        release.wait(2)
        p = P()
        launched.append(p)
        return p

    wd = Watchdog(WatchdogSettings(), slow_launch, killed.append)
    t = threading.Thread(target=wd.start)
    t.start()
    assert started.wait(2)
    wd.stop_by_user()            # while the engine is still starting
    release.set()
    t.join(2)
    assert launched and killed == launched and wd.handle is None
    wd.tick()
    assert len(launched) == 1    # nothing restarts it


def test_psn_retries_wait_for_the_ps5_to_close_the_old_session():
    wd, clock, launched, states = make([dict(rate_kbps=lambda t: 30000, exit_at=2, exit_code=2)])
    wd.min_retry_s = 4.0
    wd.start()
    run(wd, clock, 2.5)
    assert wd.status.state == State.RECOVERING
    assert wd._relaunch_at - clock.t >= 3.4   # not the usual 1 s


def test_never_connecting_gives_up_even_when_attempts_are_far_apart():
    # Through PSN each failed attempt took 35-65 s, so 3 never fell inside the
    # 120 s window and v1.48 retried forever. Before the first picture every
    # attempt counts.
    dead = dict(rate_kbps=lambda t: 0)
    wd, clock, launched, _ = make([dead] * 20, handshake_timeout_s=65, max_recoveries=2, recovery_window_s=120)
    wd.start()
    run(wd, clock, 600)
    assert wd.status.state == State.FAILED
    assert len(launched) == 3


def test_drops_after_streaming_still_age_out():
    # Once it has played, a drop now and then (far apart) keeps reconnecting.
    crash = lambda: dict(rate_kbps=lambda t: 30000, exit_at=150, exit_code=3)
    wd, clock, launched, _ = make([crash() for _ in range(5)], max_recoveries=2, recovery_window_s=120)
    wd.start()
    run(wd, clock, 620)
    assert wd.status.state == State.STREAMING
    assert len(launched) >= 4


def test_psn_connect_restarted_by_psrelay_gets_5_retries():
    # 7 Dec (v1.74): a bitrate change restarted the connect at 01:55 and
    # PSRelay gave up after 2 failed retries, with ~40% of PSN connects
    # getting through. Through PSN a connect that hasn't played gets 5 retries.
    dead = dict(rate_kbps=lambda t: 0, exit_at=10, exit_code=2)
    wd, clock, launched, _ = make([dead] * 4 + [dict(rate_kbps=lambda t: 30000)], max_recoveries=3)
    wd.min_retry_s = 4.0
    wd.start()
    run(wd, clock, 300)
    assert len(launched) == 5
    assert wd.status.state != State.FAILED


def test_psn_connect_still_gives_up_after_5_retries():
    dead = dict(rate_kbps=lambda t: 0, exit_at=10, exit_code=2)
    wd, clock, launched, _ = make([dead] * 10, max_recoveries=3)
    wd.min_retry_s = 4.0
    wd.start()
    run(wd, clock, 600)
    assert wd.status.state == State.FAILED
    assert len(launched) == 6  # the first try and 5 retries


def test_own_engine_at_home_streams_only_from_the_first_frame():
    # v1.90 (9 Dec): the handshake's traffic said "Streaming", then the PS5 quit
    # with "AvCap failed" before any video. PSRelay's engine says FIRST_FRAME.
    from psrelay.core.watchdog import State

    t = [0.0]
    h = _Signal()
    h.exact_video_signal = True
    wd = _wd(h, lambda: t[0])  # at home: traffic would normally count
    wd.start()
    for _ in range(10):
        t[0] += 0.5
        wd.tick()
    assert wd.status.state == State.STARTING
    h.video_started = True
    t[0] += 0.5
    wd.tick()
    assert wd.status.state == State.STREAMING


def test_own_engine_marker_is_first_frame_only(tmp_path):
    from psrelay.core import runner
    import inspect
    src = inspect.getsource(runner.StreamSession._new_process)
    assert 'markers=("FIRST_FRAME",) if self.engine == "psrelay"' in src


def test_a_slow_kill_or_relaunch_never_holds_the_lock():
    """v2.16 (ponytail audit 3): the watchdog kills a broken engine and
    launches the next one outside its lock, so End stream pressed meanwhile
    answers at once, and the engine being launched is stopped, not kept."""
    import threading
    import time as _t
    from psrelay.core.config import WatchdogSettings
    from psrelay.core.watchdog import State, Watchdog

    class P:
        def __init__(self, code=None):
            self.code, self.killed = code, False

        def poll(self): return self.code
        def inbound_bytes(self): return None
        def is_hung(self): return False

    clock = [0.0]
    launched, killed = [], []
    in_kill, release_kill = threading.Event(), threading.Event()
    in_launch, release_launch = threading.Event(), threading.Event()

    def launch():
        if launched:  # the relaunch: slow, like a PSN token refresh
            in_launch.set()
            release_launch.wait(5)
        p = P()
        launched.append(p)
        return p

    def kill(h):
        in_kill.set()
        release_kill.wait(5)
        killed.append(h)

    wd = Watchdog(WatchdogSettings(handshake_timeout_s=30), launch=launch, kill=kill, clock=lambda: clock[0])
    wd.start()
    clock[0] += 31  # no picture within the handshake time
    t = threading.Thread(target=wd.tick)  # faults it and kills it (slowly)
    t.start()
    assert in_kill.wait(2)
    t0 = _t.monotonic()
    with wd._lock:  # the lock is free while the kill runs
        pass
    assert _t.monotonic() - t0 < 0.2 and wd.status.state == State.RECOVERING
    release_kill.set()
    t.join(5)
    clock[0] += 60
    t = threading.Thread(target=wd.tick)  # the back-off relaunch (slowly)
    t.start()
    assert in_launch.wait(2)
    t0 = _t.monotonic()
    wd.stop_by_user("End stream")  # answers while the launch is still running
    assert _t.monotonic() - t0 < 0.2 and wd.status.state == State.STOPPED
    release_launch.set()
    t.join(5)
    assert len(launched) == 2 and launched[1] in killed and wd.handle is None
