"""Stream watchdog: notices when a stream has died or frozen and restarts it.

It watches three things, all from outside the chiaki-ng process:

  crash  the process exited with a non-zero code
  stall  inbound data dropped below `stall_min_kbps` for `stall_timeout_s`
         (UDP packets stopped arriving, typically Wi-Fi drop-outs)
  hang   the stream window has been "Not responding" for `hang_timeout_s`
         (decoder or renderer deadlock)

On any of those it kills the process tree and relaunches with the same
arguments, backing off 1s, 2s, 4s... It gives up after `max_recoveries` inside
`recovery_window_s`, so a console that has been switched off does not cause an
endless restart loop. A clean exit (code 0) means the user quit: no restart.

The logic lives in `Watchdog.tick()`, which is pure apart from the injected
`launch` / `kill` / probe callables and clock, so tests drive it with a fake
clock and fake process in milliseconds.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Protocol

from .config import WatchdogSettings


class State(str, Enum):
    IDLE = "idle"
    STARTING = "starting"  # launched, waiting for the first video data
    STREAMING = "streaming"
    RECOVERING = "recovering"  # killed after a fault, waiting to relaunch
    STOPPED = "stopped"  # user quit
    FAILED = "failed"  # gave up


class Handle(Protocol):
    """What the watchdog needs from a running chiaki-ng process."""

    def poll(self) -> int | None: ...  # exit code, or None while running
    def inbound_bytes(self) -> int | None: ...
    def is_hung(self) -> bool: ...


@dataclass
class Status:
    state: State = State.IDLE
    reason: str = ""
    recoveries: int = 0
    inbound_kbps: float = 0.0
    since: float = 0.0
    history: list[str] = field(default_factory=list)
    retry_in: float = 0.0  # seconds until the next automatic reconnect
    kbps_sum: float = 0.0  # while streaming, for the average in the stream summary
    kbps_n: int = 0
    line_loss_pct: float | None = None  # v1.86: this PC's internet was losing this much (linecheck)

    def as_dict(self) -> dict:
        return {
            "retry_in": round(self.retry_in, 1),
            "state": self.state.value,
            "reason": self.reason,
            "recoveries": self.recoveries,
            "inbound_kbps": round(self.inbound_kbps, 1),
            "line_loss_pct": self.line_loss_pct,
        }


class Watchdog:
    POLL_INTERVAL_S = 0.5
    # v1.71: after a drop, reconnect attempts that fail before the picture
    # (PSN registration, the PS5 not answering the hole punch) get their own
    # allowance and, through PSN, longer waits. 6 Dec 14:19: two drops, then a
    # registration that failed 30 s later and a reconnect 8 s after it whose
    # hole punch the PS5 never answered; that used up the reconnects and the
    # stream ended. Back-to-back PSN sessions seem to leave the PS5 unable to
    # answer for a while.
    CONNECT_RETRIES = 3  # failed reconnect attempts in a row after a drop, at least
    # v1.76: through PSN, 10 then 20 s (it was 15, 30, 45 s), and at least 5
    # failed attempts before giving up, also for a connect PSRelay restarted
    # itself (a settings change). 7 Dec: about 40% of PSN connects got
    # through, and a bitrate change at 01:55 ended a 77-minute stream after 2
    # failed retries. The long waits were for stale PSN sessions, which the
    # engine deletes since v1.72. (5 retries: 6 tries in all.)
    PSN_CONNECT_RETRY_S = 10.0
    PSN_CONNECT_RETRY_MAX_S = 20.0
    PSN_CONNECT_ATTEMPTS = 5
    # v1.72: through PSN the engine keeps the session through up to 20 s of
    # silence (6 Dec: the route to the PS5 blacked out for 7-16 s about every
    # minute; a reconnect costs 15-65 s), so low traffic there only counts as
    # a stall after this long. The engine reconnects by itself after 20 s.
    PSN_STALL_S = 25.0

    def __init__(
        self,
        settings: WatchdogSettings,
        launch: Callable[[], Handle],
        kill: Callable[[Handle], None],
        on_change: Callable[[Status], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
        video_signal_only: bool = False,
        line_check: Callable[[], float | None] | None = None,
        line_check_sync: bool = False,
    ):
        # video_signal_only: decide "streaming" only from the engine saying the
        # video started (handle.video_started), never from network traffic.
        # Through PSN the console has no local address, so traffic can only be
        # measured across every adapter, and ordinary background traffic would
        # look like a stream (v1.14: chiaki-ng restarted in a loop, PSRelay's
        # engine sat on a black screen).
        self.video_signal_only = video_signal_only
        self.cfg = settings.normalised()
        self._launch = launch
        self._kill = kill
        self._on_change = on_change or (lambda s: None)
        self._clock = clock
        self.status = Status()
        self.handle: Handle | None = None
        self._fault_times: list[float] = []
        self._relaunch_at = 0.0
        self._last_bytes: int | None = None
        self._last_sample_t = 0.0
        self._low_since: float | None = None
        self._hung_since: float | None = None
        self._started_at = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()  # tick() vs start() from the UI thread
        self._stopped = False  # the user ended it: never (re)start an engine after this
        # v2.16 (ponytail audit 3): a kill (up to 5-10 s) and a relaunch (through
        # PSN it first refreshes the token over HTTP) run after tick() lets go
        # of the lock, so End stream, Reconnect and Retry never wait on them.
        self._to_kill: list[Handle] = []
        self._spawn_due = False
        self._gen = 0  # bumped by start() and stop_by_user(): a relaunch begun before is dropped
        self.min_retry_s = 0.0  # through PSN: give the PS5 time to close the old session first
        # v1.86 (core/linecheck.py): before a reconnect, is this PC's own
        # internet losing packets? Then say so and wait longer instead of
        # reconnecting into it (7 Dec: 5 reconnects in ~4 minutes into a line
        # that lost 6-11% of its packets to anywhere).
        self._line_check = line_check
        self._line_sync = line_check_sync  # tests: run the check inline
        self._line_running = False
        self._line_started = 0.0
        self._line_pct: float | None = None
        self._line_fresh = False  # a result from a check started after the last fault
        self._line_waits = 0
        self._skip_line_check = False

    # ---- public API --------------------------------------------------------
    def start(self) -> None:
        self._start(unless_stopped=False)

    def start_unless_stopped(self) -> bool:
        """start(), unless the user ended the stream (a manual Reconnect takes
        seconds; End Stream pressed meanwhile must win)."""
        return self._start(unless_stopped=True)

    def _start(self, unless_stopped: bool) -> bool:
        with self._lock:
            if unless_stopped and self._stopped:
                return False
            self._stopped = False
            self._gen += 1
            gen = self._gen
            # A back-off relaunch may have just spawned one: never leave it orphaned.
            old, self.handle = self.handle, None
            self._fault_times.clear()
            self._connect_fails = 0
            self._ever_streamed = False
            self.status.recoveries = 0
            # Not RECOVERING any more: tick() must not launch a second engine meanwhile.
            self._spawn_due = False
            self.status.state = State.STARTING
        # Launched outside the lock, as tick() does: through PSN building the
        # engine's settings may renew the token over HTTP, and End Stream needs the lock.
        self._spawn_unlocked(gen)
        if old is not None:
            self._kill(old)
        return True

    def stop_by_user(self, why: str = "") -> None:
        # Set first, without waiting: an engine the watchdog thread is starting
        # right now (a reconnect through PSN can take seconds) sees it and is
        # stopped as soon as it exists, instead of running with nothing
        # watching it.
        self._stopped = True
        with self._lock:
            self._gen += 1
            h, self.handle = self.handle, None
        # Detach before killing: a graceful quit takes a few seconds, and the
        # watchdog thread must not see that exit and act on it meanwhile.
        if h is not None:
            if why:
                try:
                    h.quit_why = why  # v1.93: the engine's END line says who ended it
                except Exception:
                    pass
            self._kill(h)  # its last stats arrive before the summary is built
        self._set(State.STOPPED, "Stream ended")

    def retry_now(self) -> None:
        """Skip the back-off wait (the user pressed Retry now), and the
        internet check: the user wants a try now."""
        if self.status.state == State.RECOVERING:
            self._relaunch_at = self._clock()
            self._skip_line_check = True

    def run_in_background(self) -> None:
        self._stop.clear()

        def loop():
            while not self._stop.is_set() and self.status.state not in (State.STOPPED, State.FAILED):
                self.tick()
                self._stop.wait(self.POLL_INTERVAL_S)

        self._thread = threading.Thread(target=loop, name="psrelay-watchdog", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()

    # ---- core logic --------------------------------------------------------
    def tick(self) -> None:
        with self._lock:
            self._tick()
            kills, self._to_kill = self._to_kill, []
            spawn, self._spawn_due = self._spawn_due, False
            gen = self._gen
        for h in kills:  # outside the lock (see _to_kill)
            self._kill(h)
        if spawn:
            self._spawn_unlocked(gen)

    def _spawn_unlocked(self, gen: int) -> None:
        """A back-off relaunch, launched outside the lock. If the user ended the
        stream or pressed Reconnect meanwhile, the new engine is stopped."""
        with self._lock:
            if gen != self._gen or self._stopped:
                return
            self._before_spawn()
        try:
            h = self._launch()
        except Exception as e:  # missing exe, permissions...
            with self._lock:
                if gen == self._gen and not self._stopped:
                    self.handle = None
                    if getattr(e, "transient", False):
                        # Sony couldn't be reached to renew the PSN token: the
                        # internet is often still down right after a drop, so
                        # that's one more failed try, not the end.
                        self._fault(str(e).rstrip("."))
                    else:
                        self._set(State.FAILED, f"Couldn't start the streaming engine: {e}")
            return
        with self._lock:
            ok = gen == self._gen and not self._stopped
            if ok:
                self._installed(h)
        if not ok:
            self._kill(h)

    def _tick(self) -> None:
        if self._stopped:
            return
        now = self._clock()
        st = self.status.state

        if st == State.RECOVERING:
            self.status.retry_in = max(0.0, self._relaunch_at - now)
            if (self._line_waits and not self._line_running and not self._line_fresh
                    and now >= self._relaunch_at - self.LINE_CHECK_LEAD_S):
                self._begin_line_check()  # waiting on a lossy line: check again just before the try
            if now >= self._relaunch_at and not self._line_says_wait(now):
                self._spawn_due = True  # tick() launches it outside the lock
            return
        h = self.handle  # one snapshot: another thread may detach it mid-tick
        if st not in (State.STARTING, State.STREAMING) or h is None:
            return

        code = h.poll()
        if code is not None:
            if self.handle is h:
                self.handle = None
            if code == 0:
                self._set(State.STOPPED, "Stream ended")
            else:
                self._fault(f"The streaming engine stopped unexpectedly (code {code if abs(code) < 0x10000 else hex(code & 0xFFFFFFFF)})")  # 0xc0000005: Windows' own crash codes
            return

        kbps = self._sample_rate(now, h)

        if h.is_hung():
            self._hung_since = self._hung_since or now
            if now - self._hung_since >= self.cfg.hang_timeout_s:
                self._fault("Video window stopped responding")
                return
        else:
            self._hung_since = None

        if st == State.STARTING:
            signal = getattr(h, "video_started", None)  # None: this engine can't say
            if signal:
                self._low_since = None
                self._set(State.STREAMING, "Streaming")
            elif not self.video_signal_only and not getattr(h, "exact_video_signal", False) and kbps is not None and kbps >= self.cfg.stall_min_kbps:
                # At home the traffic is measured on the adapter that reaches
                # the console, so it's a reliable sign on its own.
                self._low_since = None
                self._set(State.STREAMING, "Streaming")
            elif getattr(h, "waiting_pin", False):
                self._started_at = now  # v2.51: the player is typing the PS5's login PIN
            elif now - self._started_at >= self.cfg.handshake_timeout_s:
                if self.video_signal_only and not getattr(h, "saw_output", True):
                    # The engine shows no log at all, so it can't tell us: trust
                    # the running process rather than kill a stream that works.
                    self._set(State.STREAMING, "Streaming")
                else:
                    self._fault("No video arrived from the PS5")
            return

        # STREAMING
        if kbps is None:
            return
        self.status.kbps_sum += kbps
        self.status.kbps_n += 1
        # v2.30: a PS5 that blocks its picture may send none; the engine still
        # reconnects if it stops answering.
        if kbps < self.cfg.stall_min_kbps and not getattr(h, "blocked", False):
            self._low_since = self._low_since or now
            limit = max(self.cfg.stall_timeout_s, self.PSN_STALL_S) if self.video_signal_only else self.cfg.stall_timeout_s
            if now - self._low_since >= limit:
                self._fault(f"Stream stalled (no data for {limit:g}s)")
        else:
            self._low_since = None

    # ---- internals ---------------------------------------------------------
    def _sample_rate(self, now: float, h=None) -> float | None:
        h = h or self.handle
        b = h.inbound_bytes() if h else None
        if b is None:
            return None
        if self._last_bytes is None:
            self._last_bytes, self._last_sample_t = b, now
            return None
        dt = now - self._last_sample_t
        if dt <= 0:
            return None
        kbps = max(0, b - self._last_bytes) * 8 / 1000 / dt
        self._last_bytes, self._last_sample_t = b, now
        # Light smoothing so the badge doesn't flicker; stall logic uses raw kbps.
        self.status.inbound_kbps = kbps if self.status.inbound_kbps == 0 else 0.6 * kbps + 0.4 * self.status.inbound_kbps
        return kbps

    # ---- the internet check (v1.86) ---------------------------------------
    LINE_CHECK_FROM = 2     # wait for the check's answer from the 2nd reconnect on (the 1st goes at once)
    LINE_CHECK_MAX_S = 10.0  # never hold a reconnect longer than this for an unfinished check
    LINE_CHECK_LEAD_S = 7.0  # on a lossy line, the next check starts this long before the try (it takes ~6 s)

    def _begin_line_check(self) -> None:
        if self._line_check is None or self._line_running:
            return
        self._line_running = True
        self._line_fresh = False
        self._line_started = self._clock()

        def run():
            try:
                pct = self._line_check()
            except Exception:
                pct = None
            self._line_pct = pct
            self._line_fresh = True
            self._line_running = False

        if self._line_sync:
            run()
        else:
            threading.Thread(target=run, name="psrelay-linecheck", daemon=True).start()

    def _line_says_wait(self, now: float) -> bool:
        """At reconnect time: True to hold off (the check is still running, or
        it found the internet losing packets: then a longer wait is set)."""
        from . import linecheck

        if self._line_check is None:
            return False
        if self._skip_line_check:
            self._skip_line_check = False
            return False
        if self._line_running:
            # The first reconnect after a drop doesn't wait for the answer.
            first = self.status.recoveries < self.LINE_CHECK_FROM and not self._line_waits
            if first or now - self._line_started >= self.LINE_CHECK_MAX_S:
                return False
            return True
        if not self._line_fresh or not linecheck.lossy(self._line_pct):
            self._line_waits = 0
            self.status.line_loss_pct = None
            return False
        wait = linecheck.WAITS_S[min(self._line_waits, len(linecheck.WAITS_S) - 1)]
        self._line_waits += 1
        self._relaunch_at = now + wait
        self.status.retry_in = wait
        self.status.line_loss_pct = self._line_pct
        self._line_fresh = False  # checked again just before the next try (LINE_CHECK_LEAD_S)
        self._set(State.RECOVERING, linecheck.message(self._line_pct, wait))
        return True

    def _before_spawn(self) -> None:
        self._line_fresh = False
        self._last_bytes = None
        self._low_since = None
        self._hung_since = None
        self.status.inbound_kbps = 0.0

    def _installed(self, h: Handle) -> None:
        self.handle = h
        self._started_at = self._clock()
        label = "Reconnecting" if self.status.recoveries else "Connecting"
        self._set(State.STARTING, label)

    def _fault(self, reason: str) -> None:
        now = self._clock()
        from_stream = self.status.state == State.STREAMING
        if self.handle is not None:
            try:
                self.handle.quit_why = f"watchdog: {reason}"  # v1.93, for the engine's END line
            except Exception:
                pass
            self._to_kill.append(self.handle)  # killed by tick() once the lock is free
            self.handle = None
        ever = getattr(self, "_ever_streamed", False)
        if ever and not from_stream and self.cfg.max_recoveries > 0:
            # A reconnect attempt after a drop failed before the picture.
            fails = getattr(self, "_connect_fails", 0) + 1
            self._connect_fails = fails
            allowed = max(self.CONNECT_RETRIES, self.cfg.max_recoveries)
            if self.min_retry_s > 0:
                allowed = max(allowed, self.PSN_CONNECT_ATTEMPTS)
            if fails > allowed:
                self._set(State.FAILED, f"{reason}. Gave up after {fails} tries to reconnect.")
                return
            self.status.recoveries += 1
            delay = min(8.0, 2.0 ** (fails - 1))
            if self.min_retry_s > 0:
                delay = max(delay, min(self.PSN_CONNECT_RETRY_MAX_S, self.PSN_CONNECT_RETRY_S * fails))
            self._relaunch_at = now + delay
            self._set(State.RECOVERING, f"{reason}. Reconnecting in {delay:g}s")
            self._begin_line_check()
            return
        if from_stream:
            self._connect_fails = 0
        # Only once the stream has played do old faults age out (a drop now
        # and then mid-stream shouldn't end it). While still connecting,
        # every failed attempt counts: attempts 35-65 s apart through PSN
        # never had 3 inside the window and retried forever (2 Dec, v1.48).
        if getattr(self, "_ever_streamed", False):
            self._fault_times = [t for t in self._fault_times if now - t < self.cfg.recovery_window_s]
        cap = self.cfg.max_recoveries
        if self.min_retry_s > 0 and not from_stream and cap > 0:
            cap = max(cap, self.PSN_CONNECT_ATTEMPTS)  # a PSN connect that hasn't played yet
        if len(self._fault_times) >= cap:
            self._set(State.FAILED, f"{reason}. Gave up after {len(self._fault_times)} reconnects.")
            return
        self._fault_times.append(now)
        self.status.recoveries += 1
        # Through PSN each further try waits longer (4, 8, 12 s): tries 32 s
        # apart failed at registration and at the PS5's answer (5 Dec).
        delay = max(min(12.0, self.min_retry_s * len(self._fault_times)), min(8.0, 2 ** (len(self._fault_times) - 1)))
        self._relaunch_at = now + delay
        self._set(State.RECOVERING, f"{reason}. Reconnecting in {delay:g}s")
        self._begin_line_check()

    def _set(self, state: State, reason: str) -> None:
        if state == State.STREAMING:
            self._ever_streamed = True
        self.status.state = state
        self.status.reason = reason
        self.status.since = self._clock()
        self.status.history.append(f"{state.value}: {reason}")
        del self.status.history[:-50]
        try:
            self._on_change(self.status)
        except Exception:
            pass  # a UI callback must never take the watchdog down
