"""Starts and supervises one streaming session.

PSRelay's own engine (core/engine.py) streams: the session finds the console
(home network or PSN), launches the engine with its settings on stdin, and the
watchdog owns the process from then on (restarts, back-off, the report).
"""

from __future__ import annotations

import queue
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import chiaki, linecheck
from .config import OVERLAY_MODES, AppConfig, Console, app_dir
from .probes import AdapterTraffic, ProcessProbe, psutil
from .watchdog import State, Status, Watchdog

ABOVE_NORMAL_PRIORITY_CLASS = 0x00008000
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
NORMAL_PRIORITY_CLASS = 0x00000020


# Log lines that mean the video really started. PSRelay's engine prints
# FIRST_FRAME; chiaki-ng prints libchiaki's log (lib/src/streamconnection.c,
# videoreceiver.c) once the console starts streaming.
VIDEO_MARKERS = ("FIRST_FRAME", "successfully received streaminfo", "BANG received", "Video Profiles:")


class _SharedLog:
    """One writer per log file, shared by every engine run that day.

    Each run used to open the file itself; when an old engine was still
    shutting down next to a new one, two handles appended at once and lines
    were cut or written over. Whole lines are now written under one lock.
    """

    _open: dict[str, "_SharedLog"] = {}
    _guard = threading.Lock()

    # v1.69: what gets written. A lossy minute made libchiaki write the same
    # warning per frame ("FEC failed", "reporting corrupt frame(s)", "Missing
    # reference"), hundreds of lines a minute that said nothing new. Lines of
    # the same shape (numbers aside) beyond BURST in WINDOW_S are counted and
    # written once as "... N more like: <line>", so the counts stay. Past
    # MAX_BYTES in a day only PSRelay's own lines are kept.
    BURST = 5
    WINDOW_S = 2.0
    MAX_BYTES = 64 * 1024 * 1024
    ALWAYS = ("STATS ", "LATENCY ", "LATTEST ", "READY", "FIRST_FRAME", "QUIT", "END ", "CRASH ", "STATUS ", "NOTICE ", "BLOCKED ", "LINK ", "DRAWNORMAL ", "AUTOREFRESH", "[psrelay]", "---")

    def __init__(self, path: Path, clock: Callable[[], float] = time.monotonic):
        self.f = open(path, "a", encoding="utf-8", errors="replace", buffering=1)
        self.lock = threading.Lock()
        self.clock = clock
        try:
            self.size = path.stat().st_size
        except OSError:
            self.size = 0
        self._shapes: dict[str, list] = {}  # shape -> [window start, lines, suppressed, example]
        self._swept = 0.0
        self.full = False
        self.dropped = 0

    @staticmethod
    def _shape(text: str) -> str:
        import re

        return re.sub(r"\d+(\.\d+)?", "#", text)[:200]

    def _emit(self, text: str) -> None:
        try:
            self.f.write(text)
            self.size += len(text)
        except (OSError, ValueError):
            pass

    def _sweep(self, now: float) -> None:
        for k, w in list(self._shapes.items()):
            if now - w[0] >= self.WINDOW_S:
                if w[2]:
                    self._emit(f"[log] ... {w[2]} more like: {w[3].rstrip()}\n")
                del self._shapes[k]

    @classmethod
    def get(cls, path: Path) -> "_SharedLog":
        key = str(path)
        with cls._guard:
            log = cls._open.get(key)
            if log is None or log.f.closed:
                log = cls._open[key] = cls(path)
            return log

    def write(self, text: str) -> None:
        with self.lock:
            now = self.clock()
            if now - self._swept >= self.WINDOW_S:
                self._swept = now
                self._sweep(now)
            body = text.lstrip()
            always = body.startswith(self.ALWAYS)
            if self.size >= self.MAX_BYTES and not always:
                if not self.full:
                    self.full = True
                    self._emit(f"[log] today's log reached {self.MAX_BYTES // (1024 * 1024)} MB: "
                               "only PSRelay's own lines from here\n")
                self.dropped += 1
                return
            if not always:
                # The engine prefixes libchiaki's lines with its time ("[chiaki +12.34]").
                key = self._shape(body)
                w = self._shapes.get(key)
                if w is None or now - w[0] >= self.WINDOW_S:
                    if w is not None and w[2]:
                        self._emit(f"[log] ... {w[2]} more like: {w[3].rstrip()}\n")
                    w = self._shapes[key] = [now, 0, 0, ""]
                w[1] += 1
                if w[1] > self.BURST:
                    w[2] += 1
                    w[3] = text
                    return
            self._emit(text)


class ChiakiProcess:
    """A launched chiaki-ng, adapted to the watchdog's Handle protocol."""

    def __init__(self, cmd: list[str], log_path: Path, raise_priority: bool, traffic: Callable[[], int | None],
                 stdin_text: str | None = None, on_line: Callable[[str], None] | None = None,
                 markers: tuple[str, ...] = VIDEO_MARKERS):
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = _SharedLog.get(log_path)
        self._log.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} {' '.join(cmd)}\n")
        flags = 0
        if sys.platform == "win32" and raise_priority:
            flags |= ABOVE_NORMAL_PRIORITY_CLASS
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
            creationflags=flags,
            text=True,
            encoding="utf-8",  # chiaki-ng and the engine write UTF-8 (device names in any language)
            errors="replace",
        )
        if stdin_text is not None:
            # Connection details (including the console's keys) go over a
            # pipe, never on the command line where other programs can read them.
            # PSRelay's engine keeps reading stdin for commands (OVERLAY n) and
            # ends the stream if it closes, so it's kept open; chiaki-ng
            # gets no stdin text and isn't affected.
            try:
                self.proc.stdin.write(stdin_text)
                self.proc.stdin.flush()
            except OSError:
                pass
        self.probe = ProcessProbe(self.proc.pid)
        self.traffic = traffic
        self.on_line = on_line
        self.saw_output = False
        self.video_started = False  # set from the engine's log, see VIDEO_MARKERS
        # v1.90: PSRelay's engine says FIRST_FRAME when a picture is decoded, so
        # only that counts, and the watchdog doesn't go by traffic (9 Dec: the
        # handshake's traffic read as "Streaming" at home, then the PS5 quit with
        # "AvCap failed" before any video).
        self._markers = markers
        self.exact_video_signal = markers == ("FIRST_FRAME",)
        self.last_lines: list[str] = []
        # v2.22: on_line runs on its own thread. It reaches the UI (the
        # WebView's evaluate_js waits for the page), and while it waited here
        # nothing read the pipe: once the pipe filled, every engine thread
        # that logs (render, input, libchiaki's) stopped at its next line.
        self._lines: queue.SimpleQueue = queue.SimpleQueue()
        self._drained = threading.Event()
        if on_line is None:
            self._drained.set()
        else:
            threading.Thread(target=self._dispatch, name="chiaki-lines", daemon=True).start()
        threading.Thread(target=self._pump, name="chiaki-log", daemon=True).start()

    def send(self, command: str) -> None:
        """A command line for PSRelay's engine (e.g. "OVERLAY 1")."""
        try:
            if self.proc.stdin and not self.proc.stdin.closed:
                self.proc.stdin.write(command + "\n")
                self.proc.stdin.flush()
        except (OSError, ValueError):
            pass

    def _pump(self):
        # Draining the pipe matters: a full pipe would block the engine's
        # logging and freeze the stream. This thread only reads: lines go to
        # the log file, a small ring buffer and the queue for on_line.
        assert self.proc.stdout is not None
        try:
            for line in self.proc.stdout:
                self._log.write(line if line.endswith("\n") else line + "\n")
                self.saw_output = True
                if not self.video_started and any(m in line for m in self._markers):
                    self.video_started = True
                if self.on_line:
                    self._lines.put(line)
                self.last_lines.append(line.rstrip())
                del self.last_lines[:-40]
        finally:
            self._lines.put(None)  # the engine has exited (its output closed)

    def _dispatch(self):
        # The engine's lines in order, as fast as on_line takes them.
        while True:
            line = self._lines.get()
            if line is None:
                break
            try:
                self.on_line(line)
            except Exception:
                pass
        self._drained.set()

    def wait_drained(self, timeout: float) -> bool:
        """True once every line the engine wrote has been handed to on_line."""
        return self._drained.wait(timeout)

    def poll(self):
        code = self.proc.poll()
        if code is not None:
            # Its last lines (QUIT, END, the last STATS) reach on_line before
            # anyone acts on the exit, as when on_line ran on the pump thread.
            self._drained.wait(0.5)
        return code

    def inbound_bytes(self):
        return self.traffic()

    def is_hung(self):
        return self.probe.is_hung()


GRACEFUL_QUIT_S = 5.0
# v2.16: through PSN the engine deletes the PSN session before it exits and
# gives itself up to 9 s for that (its reaper). Killed at 5 s, the old session
# stayed open and the next connect could be refused (HTTP 403, 6 Dec).
GRACEFUL_QUIT_PSN_S = 10.0


def kill_tree(handle) -> None:
    proc = getattr(handle, "proc", None)
    if proc is None or proc.poll() is not None:
        return
    # PSRelay's engine first gets the chance to end the stream properly: it
    # tells the PS5 and PSN the session is over. Killed outright, the PS5
    # keeps holding the old session, and the next connection gets no answer
    # (seen: "Your PS5 didn't answer through PSN" right after Reconnect).
    if hasattr(handle, "send") and getattr(proc, "stdin", None) is not None and not proc.stdin.closed:
        # v1.93: with why (the engine's END line says who ended the run).
        why = " ".join(str(getattr(handle, "quit_why", "") or "").split())[:150]
        handle.send(f"QUIT {why}" if why else "QUIT")
        try:
            proc.wait(timeout=getattr(handle, "quit_wait_s", GRACEFUL_QUIT_S))
            if hasattr(handle, "wait_drained"):
                handle.wait_drained(1.0)  # its END line reaches the report first
            return
        except subprocess.TimeoutExpired:
            pass  # stuck: end it below
    if psutil is not None:
        try:
            parent = psutil.Process(proc.pid)
            kids = parent.children(recursive=True)
            for p in kids + [parent]:
                p.terminate()
            _, alive = psutil.wait_procs(kids + [parent], timeout=2.0)
            for p in alive:
                p.kill()
            return
        except psutil.Error:
            pass
    proc.kill()


def set_own_priority(background: bool) -> None:
    """While a stream runs, PSRelay steps aside so chiaki-ng gets the CPU."""
    if sys.platform != "win32" or psutil is None:
        return
    try:
        psutil.Process().nice(BELOW_NORMAL_PRIORITY_CLASS if background else NORMAL_PRIORITY_CLASS)
    except psutil.Error:
        pass


class StreamSession:
    STEPS = ("Starting the streaming engine", "Loading your settings", "Checking your network", "Waking your PS5", "Connecting to PS5", "Streaming")
    AWAY_STEPS = ("Starting the streaming engine", "Loading your settings", "Checking your network", "Signing in to PSN", "Connecting through PSN", "Streaming")
    # Through PSN, connecting can take a while: several round trips to Sony's
    # servers (each allowed 30 s in PSRelay's engine) before the console answers.
    AWAY_HANDSHAKE_S = 150.0
    PSN_JOIN_WAIT_S = 20  # v1.82: the PS5's time to join a PSN session (the try after a no-answer: 50 s)

    def __init__(self, cfg: AppConfig, console: Console, on_event: Callable[[dict], None], psn_account=None, via_psn: bool = False):
        self.cfg = cfg
        self.console = console
        self.on_event = on_event
        self.psn_account = psn_account  # psn.Account when signed in, else None
        self.route = "psn" if via_psn else getattr(console, "route", "auto")  # via_psn: this stream only
        self.watchdog: Watchdog | None = None
        self.exe: Path | None = None
        self.mode = "home"  # "home": direct on the LAN; "away": through PSN
        self.engine = "psrelay"  # PSRelay's engine streams; chiaki-ng only pairs consoles
        self._exe = None
        self._psn_no_answer = False  # the last PSN try: the PS5 never answered (v1.82)
        self._draw_normal = ""  # v2.55: what the full picture costs to draw (the engine's DRAWNORMAL line)
        self._link = ""  # v2.41: what this stream's connection test measured (the engine's LINK line)
        self._login_pin = ""  # v2.51: the PS5's, kept for this stream's reconnects only: never saved or logged
        self._link_skipped = False  # this try skipped the test, and no picture came yet
        from .report import StreamReport

        cfg.refresh_experiments()  # an exp_* edit made while PSRelay was open counts
        s = cfg.stream.normalised()
        self.report = StreamReport(console.name, settings={"resolution": s.resolution, "fps": s.fps,
                                                           "bitrate_mbps": s.bitrate_mbps, "codec": s.codec,
                                                           "upscale_to": s.upscale_to, **study_settings(s)})
        if s.exp_launch_rtt_ms or s.exp_start_bitrate or s.exp_bitrate_nudge:  # an A/B test: record which arm this stream was
            self.report.settings["experiment"] = {"launch_rtt_ms": s.exp_launch_rtt_ms, "start_bitrate": s.exp_start_bitrate,
                                                  "bitrate_nudge": s.exp_bitrate_nudge}
        if console.psn_only or self.route == "psn":
            self.report.route = "away"  # even if it fails before a route is chosen
        self.wifi = None  # Wi-Fi performance mode while the stream runs
        # Cancel while connecting: finding, waking and PSN sign-in take many
        # seconds before the engine starts; stop() during them must stick.
        self._cancelled = threading.Event()
        from .report import RateCeilingWatch

        self._ceiling = RateCeilingWatch()
        from .report import TargetRecoveryWatch

        self._recovery = TargetRecoveryWatch(int(s.bitrate_mbps) * 1000)
        self._auto_refreshes: list[float] = []  # when PSRelay refreshed the stream itself (monotonic)
        self._lifecycle = threading.Lock()  # launch vs stop: one at a time
        self._connecting = False
        self._auto_mbps: dict[str, int] = {}  # auto bitrate: the rate asked for, per route, this stream
        self._auto_stream_done = False  # the finished stream was learned from (STOPPED can come twice)
        self._last_state = None
        self._auto_logged = None

    PSN_SETTLE_S = 4.0
    CC_HINT_STREAMS = 3
    # v2.40, set in the Control Center for this stream only: (minutes, when it
    # ends) and the output's name ("": Windows' default).
    sleep_timer: tuple | None = None
    sound_output = ""

    def _stream(self):
        """The stream settings for the next (re)start: the user's, with the
        auto bitrate applied. (A 1440p/4K request is already 1080p upscaled
        here, StreamSettings.normalised(): a PS5 streams at most 1080p.)"""
        import dataclasses

        s = self.cfg.stream.normalised()
        if s.bitrate_auto:
            mbps = self._auto_rate(s.bitrate_mbps)
            if mbps != s.bitrate_mbps:
                s = dataclasses.replace(s, bitrate_mbps=mbps)
        return s

    def _auto_rate(self, max_mbps: int) -> int:
        """Auto bitrate: the rate learned for this console and route (core/autobitrate.py)."""
        from . import autobitrate
        from .applog import log

        learned = int(getattr(self.console, autobitrate.learned_attr(self.mode), 0) or 0)
        cur = autobitrate.start_mbps(max_mbps, self._auto_mbps.get(self.mode) or learned)
        self._auto_mbps[self.mode] = cur
        if self._auto_logged != (self.mode, cur, max_mbps):
            self._auto_logged = (self.mode, cur, max_mbps)
            log.info("Auto bitrate: asking for %d Mbps (%s, learned %s, at most %d)", cur, self.mode,
                     f"{learned} Mbps" if learned else "nothing yet", max_mbps)
        self.report.settings["bitrate_mbps"] = cur
        self.report.settings["bitrate_auto"] = True
        if getattr(self, "_recovery", None) is not None:
            self._recovery.asked_kbps = cur * 1000  # the auto refresh compares with what was asked
        return cur

    def _auto_learn(self, mbps: int, why: str) -> None:
        from . import autobitrate
        from .applog import log

        attr = autobitrate.learned_attr(self.mode)
        self._auto_mbps[self.mode] = mbps
        log.info("Auto bitrate: %s", why)
        if getattr(self.console, attr, 0) != mbps:
            setattr(self.console, attr, mbps)
            self._save_quietly()

    def bitrate_chosen(self) -> None:
        """The user picked a bitrate in the Control Center: the next Reconnect
        asks for it, and auto bitrate learns again from there."""
        from . import autobitrate

        getattr(self, "_auto_mbps", {}).pop(getattr(self, "mode", "home"), None)
        attr = autobitrate.learned_attr(getattr(self, "mode", "home"))
        console = getattr(self, "console", None)
        if console is not None and getattr(console, attr, 0):
            setattr(console, attr, 0)
            self._save_quietly()

    def _auto_after_drop(self) -> None:
        """A network drop mid-stream: ask for one step less on the reconnect."""
        from . import autobitrate

        s = self.cfg.stream.normalised()
        if not s.bitrate_auto:
            return
        cur = self._auto_mbps.get(self.mode) or s.bitrate_mbps
        try:
            measured = autobitrate.measured_mbps(self.report.stats)
            run = self.report.stats[self.report.run_start:]
            gradual = autobitrate.gradual_loss(run)
        except Exception:
            measured, gradual = 0.0, True
        if not gradual:
            from .applog import log

            log.info("Auto bitrate: the stream dropped at %d Mbps after a sudden cliff, not loss that built up: "
                     "reconnecting at the same rate", cur)
            return
        new = autobitrate.after_drop(cur, s.bitrate_mbps, measured)
        if new != cur:
            seen = f" (it carried at most {measured:.1f} Mbps)" if measured else ""
            self._auto_learn(new, f"the stream dropped at {cur} Mbps{seen}: reconnecting at {new} Mbps")

    def _auto_after_stream(self) -> None:
        from . import autobitrate

        s = self.cfg.stream.normalised()
        if self._auto_stream_done or not s.bitrate_auto or self.mode not in self._auto_mbps or not self.report.first_frame:
            return
        # Once per stream: closing PSRelay after a stream says STOPPED again, and
        # each one used to raise the learned rate by the whole stream's steps.
        self._auto_stream_done = True
        try:
            sm = self.report.summary()
        except Exception:
            return
        last = self.report.stats[-1] if self.report.stats else {}
        cur = self._auto_mbps[self.mode]
        new, why = autobitrate.after_stream(cur, s.bitrate_mbps, float(sm.get("played_s") or 0),
                                            int(last.get("fec_fail", 0)), int(sm.get("reconnects") or 0))
        if why:
            self._auto_learn(new, why)

    @property
    def steps(self):
        return self.AWAY_STEPS if self.mode == "away" else self.STEPS

    def _step(self, index: int, detail: str = "") -> None:
        self._log_timing(f"step {index}: {self.steps[index] if index < len(self.steps) else ''} {detail}".strip())
        self.on_event({"type": "progress", "step": index, "steps": list(self.steps), "detail": detail})

    def _log_timing(self, what: str) -> None:
        """How long connecting takes, stage by stage ("connect +12.3 s: …"):
        through PSN it took 44-76 s and the log couldn't say where."""
        t0 = getattr(self, "_t0", None)
        if t0 is None:
            return
        from .applog import log

        last = getattr(self, "_t_last", t0)
        now = time.monotonic()
        self._t_last = now
        log.info("connect +%.1f s (stage %.1f s): %s", now - t0, now - last, what)

    def start(self) -> None:
        self._connecting = True  # counts as active from now (Connect can't start a second one)
        threading.Thread(target=self._start_guarded, name="psrelay-connect", daemon=True).start()

    CEILING_NOTE = ("Picture quality dropped after a network hiccup: your PS5 is sending less than before. "
                    "Open the Control Center and choose Reconnect to restore it.")

    # v1.64: the PS5's bitrate brought back up by a fresh session, at most
    # this often, so a network that keeps failing doesn't reconnect in a loop.
    AUTO_REFRESH_MAX = 3
    AUTO_REFRESH_GAP_S = 600.0

    def auto_refresh_allowed(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        done = self._auto_refreshes
        return len(done) < self.AUTO_REFRESH_MAX and (not done or now - done[-1] >= self.AUTO_REFRESH_GAP_S)

    def _watch_ceiling(self, line: str) -> None:
        """The PS5 still holding its bitrate down long after the network
        recovered: restore it with a fresh session (v1.64), or, once that's
        been done enough, say so in the picture."""
        ceiling = getattr(self, "_ceiling", None)
        recovery = getattr(self, "_recovery", None)
        if ceiling is None:
            return
        if line.startswith("READY"):
            ceiling.reset()  # a new engine run starts at full rate again
            if recovery:
                recovery.reset()
            return
        if not line.startswith("STATS "):
            return
        from .applog import log
        from .report import parse_stats

        st = parse_stats(line)
        if not st:
            return
        if recovery and recovery.feed(st):
            if self.auto_refresh_allowed():
                # v1.86: only on a clean internet line. 7 Dec 21:24 a refresh
                # on a line losing packets cost 36 s without a picture.
                self._background(self._refresh_if_line_clean, st, recovery)
                return
            log.info("PS5 target still low, but PSRelay already refreshed the stream %d times: not again", len(self._auto_refreshes))
            self.send("NOTE " + self.CEILING_NOTE)
            return
        if ceiling.feed(st) and not self.auto_refresh_allowed():
            log.info("Bitrate held back after a loss burst (peak %.1f Mbps before): suggesting a reconnect", ceiling.peak_before)
            self.send("NOTE " + self.CEILING_NOTE)

    def _background(self, fn, *args) -> None:
        threading.Thread(target=fn, args=args, name="psrelay-refresh-check", daemon=True).start()

    def _refresh_if_line_clean(self, st: dict, recovery, check=None) -> bool:
        """The auto refresh, unless this PC's internet is losing packets (then
        a reconnect would likely cost far more than the low bitrate does)."""
        from .applog import log

        pct = (check or linecheck.measure)()
        if linecheck.lossy(pct):
            log.info("PS5 target still low, but this PC's internet is losing %g%% of its packets: not refreshing now", pct)
            recovery.retry_later()
            return False
        if getattr(self, "cancelled", False) or not self.auto_refresh_allowed():
            return False
        self._auto_refreshes.append(time.monotonic())
        log.info("PS5 target %d kbps of %d asked, network clean for %.0f s: refreshing the stream to restore it (%d/%d)",
                 st.get("ps_target", 0), recovery.asked_kbps, recovery.low_s, len(self._auto_refreshes), self.AUTO_REFRESH_MAX)
        self.report.feed_line(f"AUTOREFRESH target={st.get('ps_target', 0)} asked={recovery.asked_kbps}")
        self.on_event({"type": "auto_refresh"})
        return True

    def _start_guarded(self) -> None:
        self._t0 = time.monotonic()
        try:
            self._start()
        except Exception as e:  # without this the connecting screen stayed up for good
            from .applog import log

            log.exception("Connecting failed unexpectedly")
            self._fail(f"Something went wrong while connecting ({type(e).__name__}). Try again; if it keeps happening, "
                       "a diagnostics report (Settings → PSRelay) shows why.")
        finally:
            self._connecting = False

    @property
    def cancelled(self) -> bool:
        c = getattr(self, "_cancelled", None)
        return bool(c and c.is_set())

    def _sleep(self, seconds: float) -> bool:
        """Wait while connecting; False if the user cancelled meanwhile."""
        return not self._cancelled.wait(seconds)

    def _start(self) -> None:
        """PSRelay's engine streams; chiaki-ng only pairs consoles (its saved
        pairing keys are read here, it isn't started)."""
        from . import engine, network

        self.engine = "psrelay"
        self._step(0)
        self._exe = engine.find_engine()
        if self._exe is None:
            self._fail("PSRelay's streaming engine is missing from this copy. Download PSRelay again from the releases page.")
            return

        self._step(1)
        self._step(2)
        route = self.route
        if route == "psn":
            # Chosen in the console's options: straight to PSN, no search of
            # the home network first.
            from .applog import log

            log.info("%s: connecting through PSN (chosen in its options)", self.console.name)
            return self._start_own_engine_psn(self.console.duid)
        if self.console.psn_only:
            # At home after all? Then pair it here once: direct is the fastest
            # route, and PSN between two devices behind the same router often
            # can't connect at all.
            here = self._find_on_lan(network)
            if here is not None:
                self.on_event({"type": "pair_on_lan", "host": here.host, "name": self.console.name, "nickname": self.console.nickname})
                self._fail(f"{self.console.name} is on this network. Link it once with the code from the PS5 to play it here.")
                return
            return self._start_own_engine_psn(self.console.duid)
        lan = network.console_awake(self.console.host)  # True on, False rest, None no answer
        if lan is None:
            # Not at its usual address: it may just have a new one from the router.
            here = self._find_on_lan(network)
            if here is not None and here.host != self.console.host:
                from .applog import log

                log.info("%s moved from %s to %s on the local network", self.console.name, self.console.host, here.host)
                self.console.host = here.host
                self.on_event({"type": "console_moved", "name": self.console.name, "host": here.host})
                lan = here.awake
        if lan is None and self.psn_account and route != "home":
            return self._start_own_engine_psn("")
        # The MTU lasts until a restart: set it (admin prompt) only when it differs.
        if self.cfg.stream.mtu and network.current_mtu(self.console.host) != self.cfg.stream.mtu:
            ok, msg = network.apply_mtu(self.console.host, self.cfg.stream.mtu)
            self.on_event({"type": "notice", "level": "info" if ok else "warn", "text": msg})
        self.on_event({"type": "route", "mode": "home"})

        self._step(3)
        if lan is False:
            self._wake(network)
        else:
            self._step(3, "Already on")

        self._step(4)
        self._start_own_engine()

    def _start_own_engine(self) -> None:
        """PSRelay's engine on the home network, with the console's pairing keys."""
        from . import engine

        host = self._registered_host()
        if not host or host.get("psn_only") or len(host.get("rp_key", b"")) != 16:
            self._fail(f"{self.console.name} needs pairing on this network first: press Up on home, then Add a PS5.")
            return
        self._launch(engine.build_command(self._exe), self.cfg.watchdog,
                     stdin_text=lambda: engine.connect_config(self.console, host, self._stream(), self._engine_extra()))

    RESIGN = ("To play through PSN, sign in to PSN once more: press Up on home, then PlayStation account. "
              "Sign-ins from before v1.13 are missing the PC ID that PSN connections need.")

    def _find_on_lan(self, network):
        """The console on the local network, found by name (broadcast + address sweep).
        Only with the user's permission to search the local network."""
        if getattr(self.cfg, "lan_search", "yes") != "yes":
            return None
        names = {self.console.nickname.casefold(), self.console.name.casefold()}
        try:
            return next((d for d in network.discover() if d.name.casefold() in names), None)
        except Exception:
            return None

    def _start_own_engine_psn(self, duid: str) -> None:
        """PSRelay's engine through PSN: works from anywhere, no home network needed."""
        from . import engine, psn

        acc = self.psn_account
        if not acc:
            self._fail("Sign in to PSN (press Up on home, then PlayStation account) to connect from outside your home network.")
            return
        if not acc.remote_ready:
            self._fail(self.RESIGN)
            return
        self.mode = "away"
        self.engine = "psrelay"
        self.on_event({"type": "route", "mode": "away"})
        self._step(3)
        try:
            acc = psn.ensure_fresh(acc)
            if not duid:
                duid = self._psn_duid(psn, acc)
                if duid and not self.console.duid:
                    # Kept, so the next PSN connect skips this lookup.
                    self.console.duid = duid
                    try:
                        self.cfg.save()
                    except OSError:
                        pass
        except psn.PSNError as e:
            self._fail(str(e))
            return
        if not duid:
            self._fail(f"{self.console.name} isn't on your PSN account, or Remote Play is off on it (PS5: Settings → System → Remote Play).")
            return
        self._step(4, "Finding your PS5 through PSN. This takes a few seconds longer than at home.")
        wd = self.cfg.watchdog.normalised()
        wd.handshake_timeout_s = max(wd.handshake_timeout_s, self.AWAY_HANDSHAKE_S)

        self._psn_no_answer = False

        def details():  # fresh PSN token for every (re)start
            extra = self._engine_extra()
            # v1.82: the PS5 gets 20 s to join the PSN session (an answering
            # PS5 joins within about 18 s, and a fresh session worked where
            # waiting longer didn't), and the full wait on the try after one it
            # didn't answer, in case it's waking from rest mode.
            extra["psn_join_wait_s"] = 0 if self._psn_no_answer else self.PSN_JOIN_WAIT_S
            self._psn_no_answer = False
            return engine.psn_config(psn.ensure_fresh(self.psn_account), duid, self._stream(), extra)

        self._launch(engine.build_command(self._exe), wd, stdin_text=details)

    def _psn_duid(self, psn, acc) -> str:
        """The console's PSN device ID, matched by name on the account's console list."""
        names = {self.console.nickname.casefold(), self.console.name.casefold()}
        for c in psn.list_consoles(acc.auth_token):
            if c.get("remote_play") and c["name"].casefold() in names:
                return c["duid"]
        return ""

    def _registered_host(self) -> dict | None:
        return next((h for h in chiaki.registered_hosts() if h["nickname"] == self.console.nickname), None)

    def _launch(self, cmd: list[str], wd_settings, stdin_text=None) -> None:
        """stdin_text: a string, or a function returning one (called on every (re)start)."""
        with self._lifecycle:
            if self.cancelled:  # the user pressed Cancel while PSRelay was still connecting
                from .applog import log

                log.info("Connecting was cancelled before the engine started")
                return
            self._launch_locked(cmd, wd_settings, stdin_text)

    def _launch_locked(self, cmd: list[str], wd_settings, stdin_text=None) -> None:
        name = "engine" if self.engine == "psrelay" else "chiaki"
        self.report.engine, self.report.route = self.engine, self.mode
        from .applog import log

        log.info("Starting %s for %s (%s)", "PSRelay's engine" if self.engine == "psrelay" else "chiaki-ng", self.console.name,
                 "through PSN" if self.mode == "away" else "home network")
        self._start_wifi()
        log_path = app_dir() / "logs" / f"{name}-{datetime.now():%Y%m%d}.log"
        try:  # old logs out first (14 days, 200 MB in all), as at app start
            from .applog import prune

            prune(log_path.parent)
        except OSError:
            pass
        traffic = AdapterTraffic(self.console.host)
        self.watchdog = Watchdog(
            wd_settings,
            launch=lambda: self._new_process(cmd, log_path, traffic, stdin_text),
            kill=kill_tree,
            on_change=self._on_watchdog,
            video_signal_only=self.mode == "away" or not self.console.host,
            line_check=linecheck.measure,  # v1.86: is this PC's internet losing packets?
        )
        if self.mode == "away":
            # The PS5 needs a few seconds to close a PSN session; a new one asked
            # for at once failed with "Unknown Ctrl Error" (2 Dec, 15:27).
            self.watchdog.min_retry_s = self.PSN_SETTLE_S
        self.watchdog.start()
        self.watchdog.run_in_background()

    def _new_process(self, cmd, log_path, traffic, stdin_text) -> "ChiakiProcess":
        h = ChiakiProcess(cmd, log_path, self.cfg.raise_stream_priority, traffic,
                          stdin_text() if callable(stdin_text) else stdin_text,
                          on_line=self._engine_line,
                          markers=("FIRST_FRAME",) if self.engine == "psrelay" else VIDEO_MARKERS)
        if self.mode == "away":
            h.quit_wait_s = GRACEFUL_QUIT_PSN_S  # time to delete the PSN session (kill_tree)
        return h

    WAKE_TIMEOUT_S = 30.0

    def _wake(self, network) -> None:
        """Wake a console in rest mode, then wait until it reports "on".

        Starting the stream only once the console is fully up avoids a failed
        handshake followed by watchdog retries, which is slower overall.
        """
        host = self._registered_host()
        cred = chiaki.wake_credential(host["regist_key"]) if host else None
        if cred is None:
            self.on_event({"type": "notice", "level": "warn", "text": "Your PS5 is in rest mode and PSRelay couldn't wake it. Press the PS button on a controller paired to it."})
            return
        network.send_wakeup(self.console.host, cred)
        start = time.monotonic()
        last_send = start
        while time.monotonic() - start < self.WAKE_TIMEOUT_S:
            waited = int(time.monotonic() - start)
            self._step(3, f"Waking your PS5… {waited} s")
            if self.cancelled:
                return
            if network.console_awake(self.console.host) is True:
                self._sleep(1.5)  # let Remote Play finish starting on the console
                return
            if time.monotonic() - last_send > 5:
                network.send_wakeup(self.console.host, cred)  # UDP can be lost: resend
                last_send = time.monotonic()
            if not self._sleep(1.0):
                return
        self.on_event({"type": "notice", "level": "warn", "text": "Your PS5 didn't wake within 30 s. Trying to connect anyway."})

    def _engine_extra(self) -> dict:
        """Engine settings that aren't stream settings."""
        from . import controls

        # Button mappings saved in Settings → Controls: "0xVVVV:0xPPPP|name,a:b0,..."
        maps = [f"{vp}|{m}" for vp, m in controls.all_mappings() if "|" not in vp and "\n" not in m]
        s = self.cfg.stream.normalised()
        self._start_wifi()  # so the Control Center can show the band from the start
        codec = {"h264": "H.264", "h265": "HEVC", "h265_hdr": "HEVC HDR"}.get(s.codec, s.codec)
        where = "Streaming through PSN" if self.mode == "away" else "Streaming on your home network"
        extra = {}
        if s.latency_test:  # v1.71: per-frame timings next to the engine log (scripts/latency_report.py reads them)
            logs = app_dir() / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            extra["latency_csv"] = str(logs / f"latency-{datetime.now():%Y%m%d-%H%M%S}.csv")
        ff = self.report.first_frame
        if self.sleep_timer:  # a reconnect keeps it running
            extra["cc_timer"], extra["cc_timer_left_s"] = self.sleep_timer[0], max(61, round(self.sleep_timer[1] - time.monotonic()))
        # v2.41: a reconnect skips the connection test (1.6 to 3.8 s) when this
        # stream already measured a normal line. If that try brought no
        # picture, the next one tests again.
        extra_link = self._known_link()
        if extra_link:
            extra["known_link"] = extra_link
        if self._draw_normal:  # v2.55: so a chip that's slow by now isn't taken for normal
            extra["draw_normal"] = self._draw_normal
        return {**extra, "pad_map": maps,
                "sound_output": self.sound_output,
                "cc_played_s": round(time.time() - ff) if ff else 0,  # "End the stream?" counts reconnects too
                "menu_hold_ms": int(self.cfg.ps_long_press_ms or 450),
                "overlay": OVERLAY_MODES.index(s.overlay),
                # The in-stream Control Center's header and switches.
                "cc_console": self.console.name,
                "language": self.cfg.language,  # v2.41: the menus' own
                "cc_route": f"{where} \u00b7 {s.resolution}p {s.fps} \u00b7 {codec}",
                "cc_band": (self.wifi.band if self.wifi and self.wifi.band else ""),
                "cc_wifi": int(s.wifi_mode),
                "cc_fullscreen": int(bool(self.cfg.fullscreen)),
                # The first few streams show how to open the Control Center.
                "cc_hint": int(self.cfg.cc_hints_shown < self.CC_HINT_STREAMS)}

    QUICK_FAILS_MAX = 2  # reconnects without the test that brought no picture, before PSRelay stops skipping it

    def _known_link(self) -> str:
        if self._link_skipped:  # the last try skipped the test and no picture came
            self._link_skipped, self._link = False, ""
        return self._link if self.cfg.quick_fails < self.QUICK_FAILS_MAX else ""

    def _on_link_line(self, line: str) -> None:
        """The engine's lines that the next reconnect gets back."""
        if line.startswith("LINK "):  # only a normal line is worth remembering
            parts = line.split()
            self._link = " ".join(parts[1:4]) if parts[1:3] == ["1454", "1454"] else ""
        elif line.startswith("DRAWNORMAL "):
            self._draw_normal = line[len("DRAWNORMAL "):].strip()
        elif "PSRelay: connection test skipped" in line:
            self._link_skipped = True
        elif self._link_skipped and line.startswith("FIRST_FRAME"):
            self._link_skipped = False
            if self.cfg.quick_fails:
                self._count_quick(0)
        elif self._link_skipped and line.startswith("QUIT ") and not line.startswith("QUIT 0 ") and not self.cancelled:
            self._link_skipped, self._link = False, ""
            self._count_quick(self.cfg.quick_fails + 1)

    def _count_quick(self, n: int) -> None:
        self.cfg.quick_fails = n
        threading.Thread(target=self._save_quietly, daemon=True).start()  # not on the log thread

    def _start_wifi(self) -> None:
        if self.cfg.stream.normalised().wifi_mode and self.wifi is None:
            from .applog import log
            from .wifi import WifiPerformanceMode

            self.wifi = WifiPerformanceMode().start()
            self.report.wifi = self.wifi.describe()
            self.report.wifi_band = self.wifi.band
            log.info("%s", self.report.wifi)
            if self.wifi.adapters:
                threading.Thread(target=self._watch_wifi, args=(self.wifi,), name="psrelay-wifi", daemon=True).start()

    WIFI_SAMPLE_S = 10.0

    def _note_network(self) -> None:
        """v1.93: wired, Wi-Fi or VPN, and the link speed, for the summary (the
        logs only said so when Wi-Fi performance mode was on). No names or
        addresses."""
        from .applog import log

        try:
            from .hwcheck import detect_link

            host = self.console.host if self.mode == "home" and self.console.host else "1.1.1.1"
            link = detect_link(host)
            net = {"kind": link.kind or "unknown", "link_mbps": link.speed_mbps or None}
            if link.kind == "wifi":
                net.update({"band": link.band, "signal_pct": link.signal_pct, "rx_mbps": link.rx_mbps})
        except Exception as e:
            net = {"kind": "unknown", "error": type(e).__name__}
        if net == self.report.network:
            return
        self.report.network = net
        log.info("Network for this stream: %s", ", ".join(f"{k} {v}" for k, v in net.items() if v is not None))

    def _watch_wifi(self, wifi) -> None:
        """v1.69: log the Wi-Fi link when it changes (signal, access point,
        channel, link rate), every 10 s while the stream runs. One cached
        query, no scan, so it costs the stream nothing."""
        from .applog import log

        while self.wifi is wifi:
            try:
                note = wifi.changes()
            except Exception as e:
                log.info("Wi-Fi watch stopped: %s", e)
                return
            if note:
                log.info("%s", note)
                self.report.feed_line("WIFI " + note)
            time.sleep(self.WIFI_SAMPLE_S)

    def set_wifi_mode(self, on: bool) -> None:
        """Switched in the Control Center: takes effect at once."""
        if on:
            self._start_wifi()
        else:
            self._stop_wifi()

    def send(self, command: str) -> None:
        """A command for the running engine (e.g. "CC OPEN")."""
        h = self.watchdog.handle if self.watchdog else None
        if h is not None and hasattr(h, "send"):
            h.send(command)

    def _on_login_pin(self, wrong: bool) -> None:
        """The PS5 asks for the PIN of the user it logs in as."""
        h = self.watchdog.handle if self.watchdog else None
        if h is not None:
            h.waiting_pin = True
        if wrong:
            self._login_pin = ""
        if self._login_pin:
            self.enter_login_pin(self._login_pin)
        else:
            self.on_event({"type": "login_pin", "wrong": wrong})

    def enter_login_pin(self, pin: str) -> None:
        self._login_pin = pin
        h = self.watchdog.handle if self.watchdog else None
        if h is not None:
            h.waiting_pin = False
            self.watchdog._started_at = self.watchdog._clock()  # a full wait for the picture from here
        self.send(f"PIN {pin}")

    def set_overlay(self, mode: str) -> None:
        """Show or hide the performance strip during the stream."""
        h = self.watchdog.handle if self.watchdog else None
        if h is not None and hasattr(h, "send") and mode in OVERLAY_MODES:
            h.send(f"OVERLAY {OVERLAY_MODES.index(mode)}")

    def _engine_line(self, line: str) -> None:
        self._on_link_line(line)
        if line.startswith("QUIT ") and "didn't answer through PSN" in line:
            self._psn_no_answer = True  # v1.82: the next try gives the PS5 the full wait
        if line.startswith("QUIT 0 ") and "closed the stream" in line:
            # The user closed the stream window (Alt+F4): that's the end, not a
            # drop. Stop the watchdog now, so its stall check doesn't reconnect
            # while the engine finishes shutting down. (Off the log thread:
            # stopping waits for the engine, which needs its output read.)
            self.report.feed_line(line)
            self.report.stopped_by = self.report.stopped_by or "stream window closed (Alt+F4)"
            threading.Thread(target=self.stop, name="psrelay-user-close", daemon=True).start()
            return
        if line.startswith("LOGIN_PIN "):
            self._on_login_pin(line.split()[1] == "1")
            return
        if line.startswith("NOTICE "):  # something the user should know (engine)
            self.report.feed_line(line)
            self.on_event({"type": "notice", "text": line[7:].strip(), "level": "warn", "long": True})
            return
        if line.startswith("BLOCKED "):  # v2.30: the PS5 won't share what's on its screen (a cloud game)
            self.report.feed_line(line)
            if self.watchdog and self.watchdog.handle is not None:
                self.watchdog.handle.blocked = self.report.blocked  # no video isn't a stall then
            if self.report.blocked:
                from .report import BLOCKED_WHY

                self.on_event({"type": "notice", "text": f"{BLOCKED_WHY}. Close it on the PS5, or press the PS button once you're connected",
                               "level": "warn", "long": True})
            return
        if line.startswith(("CC ", "CCACT ", "CCSET ")):  # the in-stream Control Center
            parts = line.split()
            self.on_event({"type": "cc", "kind": parts[0], "args": parts[1:]})
            return
        if line.startswith("NAVKEY "):  # the controller, while the Control Center is open
            self.on_event({"type": "navkey", "action": line[7:].strip()})
            return
        if line.strip() == "MENU":  # Options or PS held (or Esc/F1): PSRelay's Control Center
            from .applog import log

            log.info("Control Center requested from the stream")
            self.on_event({"type": "menu"})
            return
        self.report.feed_line(line)
        self._watch_ceiling(line)
        if line.startswith(("STATUS ", "READY", "FIRST_FRAME")) and getattr(self, "_t0", None) is not None:
            self._log_timing(line.strip()[:120])
            if line.startswith("FIRST_FRAME"):
                self._t0 = None  # connected: stop timing
                if self.cfg.cc_hints_shown < self.CC_HINT_STREAMS:  # this stream showed the hint
                    self.cfg.cc_hints_shown += 1
                    # Not on this thread: it drains the engine's output, and a
                    # stall here would stall the stream.
                    threading.Thread(target=self._save_quietly, daemon=True).start()
        # PSRelay's engine says what it's doing while connecting through PSN.
        if line.startswith("STATUS ") and self.watchdog and self.watchdog.status.state == State.STARTING:
            self._step(4, line[7:].strip())

    def _on_watchdog(self, st: Status) -> None:
        if st.state == State.RECOVERING and self._last_state == State.STREAMING:
            self._auto_after_drop()  # before the watchdog relaunches (it reads _stream() then)
        self._last_state = st.state
        self.report.on_watchdog(st.state.value, st.reason, st.inbound_kbps, st.recoveries)
        if st.state in (State.STOPPED, State.FAILED) and st.kbps_n:
            self.report.kbps = [st.kbps_sum / st.kbps_n]
        from .applog import log

        if st.state == State.RECOVERING and self.report.quit_text and self.report.quit_code not in (None, 0):
            # The engine's own reason, not just "stopped unexpectedly (code 2)".
            log.info("Stream %s: %s (engine: %s)", st.state.value, st.reason, self.report.quit_text)
        else:
            log.info("Stream %s: %s", st.state.value, st.reason)
        if st.state == State.STARTING:
            # On every try: a VPN may have been turned on or off since the last one.
            threading.Thread(target=self._note_network, name="psrelay-netkind", daemon=True).start()
        if st.state == State.STREAMING:
            self._step(5)
            set_own_priority(background=True)
        elif st.state in (State.STOPPED, State.FAILED):
            set_own_priority(background=False)
            self._stop_wifi()
            self._auto_after_stream()
        evt = {"type": "watchdog", **st.as_dict(), "played": self.report.played}  # played: a picture came at least once
        if st.state == State.STARTING and st.recoveries:
            evt["reason"] = ""  # the try has begun: the screen keeps saying why it was needed
        if st.state == State.RECOVERING:
            evt["reason"] = self._plain_reason(st.reason)
            # v2.2: the reconnecting screen's "last minute before the drop"
            # (Mbps of the last 12 five-second samples, oldest first) and how
            # long the stream had been playing.
            try:
                evt["recent_mbps"] = [round(x.get("mbps") or 0.0, 1) for x in self.report.stats[-12:]]
                ff = self.report.first_frame
                evt["played_s"] = round(time.time() - ff) if ff else 0
            except Exception:
                pass
            if st.line_loss_pct is None and self.report.vpn_blocked():  # packet loss is the better answer
                from .report import VPN_WHY

                evt["reason"] = f"{VPN_WHY}. Turn it off, then choose Try now"
        if st.state in (State.STOPPED, State.FAILED):
            evt["ending"] = self.report.ending().as_dict()
        self.on_event(evt)

    def _plain_reason(self, reason: str) -> str:
        """v2.51: why it's trying again, for the player: the engine's own reason
        in plain words where it gave one (it was "stopped unexpectedly (code 2)"),
        without the seconds the screen counts down itself."""
        from .report import NO_REASON, explain

        r = self.report
        if "stopped unexpectedly" in reason and r.quit_code not in (None, 0) and r.quit_text:
            e = explain(r.quit_text)
            return e.title if e.title != NO_REASON else r.quit_text
        return re.sub(r"\. Reconnecting in [\d.]+s$", "", reason)

    def _fail(self, text: str) -> None:
        from .applog import log

        if self.cancelled:  # the user already ended it: no failure screen
            log.info("Connecting stopped (cancelled): %s", text)
            return

        log.warning("Couldn't start the stream: %s", text)
        self.report.on_watchdog("failed", text, 0, 0)
        self.on_event({"type": "watchdog", "state": State.FAILED.value, "reason": text, "recoveries": 0, "inbound_kbps": 0,
                       "ending": self.report.ending().as_dict()})

    def _save_quietly(self) -> None:
        try:
            self.cfg.save()
        except OSError:
            pass

    def reconnect(self, why: str = "Reconnecting as you asked") -> None:
        """Manual reconnect from the Control Center (also applies new settings),
        or PSRelay's auto refresh."""
        if self.watchdog is None:
            return
        wd = self.watchdog
        # v1.69: PSRelay's window shows the reconnecting screen while the old
        # session closes and the new one connects (it was black for 5-30 s).
        from .applog import log

        log.info("Reconnecting (%s)", why)
        self._last_state = None  # not a drop: no auto bitrate step
        self.on_event({"type": "watchdog", "state": "recovering", "reason": why, "recoveries": 0,
                       "retry_in": 0, "inbound_kbps": 0, "manual": True})
        # Detach the old engine before asking it to quit: it exits cleanly
        # (code 0) within a few seconds, and if the watchdog saw that it would
        # call it "Stream ended" (summary, Wi-Fi mode off) mid-reconnect.
        old, wd.handle = wd.handle, None
        if old is not None:
            _set_quit_why(old, f"reconnect: {why}")
            kill_tree(old)
            if self.mode == "away":
                time.sleep(self.PSN_SETTLE_S)  # let the PS5 close the old PSN session first
        # End Stream pressed during those seconds wins: never start it again
        # (wd.start() clears the "ended by the user" flag).
        if self._cancelled.is_set():
            return
        s = self._stream()  # the report grades against what now streams
        self.report.settings.update({"resolution": s.resolution, "fps": s.fps,
                                     "bitrate_mbps": s.bitrate_mbps, "upscale_to": s.upscale_to})
        if not wd.start_unless_stopped():
            return
        if wd._thread is None or not wd._thread.is_alive():
            wd.run_in_background()

    def _stop_wifi(self) -> None:
        w, self.wifi = self.wifi, None
        if w is not None:
            w.stop()

    def stop(self, why: str = "") -> None:
        """why (v1.93): what in PSRelay ended it ("Disconnect in the stream
        menu", "Control Center: End stream", "PSRelay closed" ...), for the log,
        the summary and the engine's END line."""
        import traceback

        from .applog import log

        caller = traceback.extract_stack(limit=3)[0]
        why = why or self.report.stopped_by or f"{caller.name}:{caller.lineno}"
        log.info("Stream stopped: %s (%s)", why,
                 "while connecting" if getattr(self, "_connecting", False) else "while streaming")
        self._cancelled.set()
        self.report.user_stopped = True
        self.report.stopped_by = self.report.stopped_by or why
        with self._lifecycle:  # an engine being launched right now is either done, or won't start
            wd = self.watchdog
        if wd is not None:
            wd.stop_by_user(why)
            wd.shutdown()
        set_own_priority(background=False)
        self._stop_wifi()

    @property
    def streaming(self) -> bool:
        """The engine is up and playing (it, not PSRelay, should get the controller)."""
        return self.watchdog is not None and self.watchdog.status.state == State.STREAMING

    @property
    def active(self) -> bool:
        if getattr(self, "_connecting", False) and not self.cancelled:
            return True
        return self.watchdog is not None and self.watchdog.status.state in (
            State.STARTING,
            State.STREAMING,
            State.RECOVERING,
        )


def _set_quit_why(handle, why: str) -> None:
    try:
        handle.quit_why = why
    except Exception:  # a handle that takes no attributes (tests)
        pass


# v1.93: the stream settings that change how a stream looks or behaves, for
# the summary (it had only resolution, fps, bitrate, codec and upscale_to, so
# a picture-fit change between streams couldn't be seen). Nothing personal:
# the microphone's name is left out.
STUDY_SETTINGS = ("bitrate_auto", "hw_decoder", "window", "pacing", "upscale", "fsr_sharpness", "fsr_denoise", "fit",
                  "color", "hdr", "hdr_sdr", "hide_broken", "overlay", "recovery", "present", "frame_gen", "boost", "wifi_mode", "latency_test",
                  "dualsense", "motion", "mic", "mic_start", "mtu")


def study_settings(s) -> dict:
    return {k: getattr(s, k) for k in STUDY_SETTINGS if hasattr(s, k)}
