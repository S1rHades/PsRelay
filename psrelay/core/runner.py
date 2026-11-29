"""Starts and supervises one streaming session.

Order of a connect:
  1. find chiaki-ng                         (step "Locating chiaki-ng")
  2. write stream settings into its store   (step "Applying stream settings")
  3. optionally set the adapter MTU         (step "Tuning network")
  4. launch `chiaki stream ...`             (step "Connecting to console")
  5. first video data arrives               (step "Streaming")
The watchdog owns the process from step 4 onwards.
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import chiaki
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


class ChiakiProcess:
    """A launched chiaki-ng, adapted to the watchdog's Handle protocol."""

    def __init__(self, cmd: list[str], log_path: Path, raise_priority: bool, traffic: Callable[[], int | None],
                 stdin_text: str | None = None, on_line: Callable[[str], None] | None = None):
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = open(log_path, "a", encoding="utf-8", errors="replace", buffering=1)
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
        self.last_lines: list[str] = []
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
        # Draining the pipe matters: a full pipe would block chiaki-ng's logger
        # and freeze the stream. Lines go to a log file and a small ring buffer.
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self._log.write(line)
            self.saw_output = True
            if not self.video_started and any(m in line for m in VIDEO_MARKERS):
                self.video_started = True
            if self.on_line:
                try:
                    self.on_line(line)
                except Exception:
                    pass
            self.last_lines.append(line.rstrip())
            del self.last_lines[:-40]
        self._log.close()

    def poll(self):
        return self.proc.poll()

    def inbound_bytes(self):
        return self.traffic()

    def is_hung(self):
        return self.probe.is_hung()


def kill_tree(handle) -> None:
    proc = getattr(handle, "proc", None)
    if proc is None or proc.poll() is not None:
        return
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
    STEPS = ("Locating chiaki-ng", "Applying stream settings", "Checking your network", "Waking your PS5", "Connecting to console", "Streaming")
    AWAY_STEPS = ("Locating chiaki-ng", "Applying stream settings", "Checking your network", "Signing in to PSN", "Connecting through PSN", "Streaming")
    # Through PSN, connecting can take a while: several round trips to Sony's
    # servers (each allowed 30 s in PSRelay's engine) before the console answers.
    AWAY_HANDSHAKE_S = 150.0

    def __init__(self, cfg: AppConfig, console: Console, on_event: Callable[[dict], None], psn_account=None):
        self.cfg = cfg
        self.console = console
        self.on_event = on_event
        self.psn_account = psn_account  # psn.Account when signed in, else None
        self.watchdog: Watchdog | None = None
        self.exe: Path | None = None
        self.mode = "home"  # "home": direct on the LAN; "away": through PSN
        self.engine = "chiaki"  # which engine this stream runs on: "chiaki" or "psrelay"
        from .report import StreamReport

        s = cfg.stream.normalised()
        self.report = StreamReport(console.name, settings={"resolution": s.resolution, "fps": s.fps,
                                                           "bitrate_mbps": s.bitrate_mbps, "codec": s.codec})
        if console.psn_only:
            self.report.route = "away"  # even if it fails before a route is chosen
        self._away_restore: dict | None = None
        self._store = None

    @property
    def steps(self):
        return self.AWAY_STEPS if self.mode == "away" else self.STEPS

    def _step(self, index: int, detail: str = "") -> None:
        self.on_event({"type": "progress", "step": index, "steps": list(self.steps), "detail": detail})

    def start(self) -> None:
        threading.Thread(target=self._start, name="psrelay-connect", daemon=True).start()

    def _start(self) -> None:
        self._step(0)
        self.exe = chiaki.find_chiaki(self.cfg.chiaki_path)
        if self.exe is None:
            self._fail("chiaki-ng isn't installed, or PSRelay can't find it. Set its location in Settings → Advanced.")
            return

        self._step(1)
        try:
            store = chiaki.detect_store(self.exe)
            chiaki.apply_stream_settings(store, self.cfg.stream, chiaki.backup_path())
            from . import controls

            controls.apply(store, self.cfg.controls)
        except Exception as e:
            self._fail(f"Couldn't write chiaki-ng's settings: {e}")
            return

        self._step(2)
        from . import network

        if self.console.psn_only:
            # At home after all? Then pair it here once: direct is the fastest
            # route, and PSN between two devices behind the same router often
            # can't connect at all.
            here = self._find_on_lan(network)
            if here is not None:
                self.on_event({"type": "pair_on_lan", "host": here.host, "name": self.console.name, "nickname": self.console.nickname})
                self._fail(f"{self.console.name} is on this network. Link it once with the code from the PS5 to play it here.")
                return
            if self._own_engine_exe():
                return self._start_own_engine_psn(self.console.duid)
            return self._start_psn_only(store, network)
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
        if lan is None and self.psn_account:
            if self._own_engine_exe():
                return self._start_own_engine_psn("")
            host = self._registered_host()
            if host and len(host.get("mac", b"")) == 6:
                self.mode = "away"
                self.on_event({"type": "route", "mode": "away"})
                return self._start_away(store, host)
        if self.cfg.stream.mtu:
            ok, msg = network.apply_mtu(self.console.host, self.cfg.stream.mtu)
            self.on_event({"type": "notice", "level": "info" if ok else "warn", "text": msg})
        self.on_event({"type": "route", "mode": "home"})

        self._step(3)
        if lan is False:
            self._wake(network)
        else:
            self._step(3, "Already on")

        self._step(4)
        if self.cfg.stream.normalised().engine == "psrelay":
            if self._start_own_engine():
                return
        cmd = chiaki.build_stream_command(self.exe, self.console, self.cfg)
        self._launch(cmd, self.cfg.watchdog)

    def _start_own_engine(self) -> bool:
        """PSRelay's own engine (libchiaki + Vulkan). False = use chiaki-ng instead."""
        from . import engine

        exe = engine.find_engine()
        host = self._registered_host()
        if exe is None:
            self.on_event({"type": "notice", "level": "warn", "text": "PSRelay's engine isn't in this copy, so chiaki-ng is used."})
            return False
        if not host or host.get("psn_only") or len(host.get("rp_key", b"")) != 16:
            self.on_event({"type": "notice", "level": "warn", "text": "PSRelay's engine needs the console paired on this network. Using chiaki-ng."})
            return False
        self.engine = "psrelay"
        self._launch(engine.build_command(exe), self.cfg.watchdog,
                     stdin_text=engine.connect_config(self.console, host, self.cfg.stream, self._engine_extra()))
        return True

    RESIGN = ("To play through PSN, sign in to PSN once more in Settings → Consoles & Pairing. "
              "Sign-ins from before v1.13 are missing the PC ID that PSN connections need.")

    def _find_on_lan(self, network):
        """The console on the local network, found by name (broadcast + address sweep)."""
        names = {self.console.nickname.casefold(), self.console.name.casefold()}
        try:
            return next((d for d in network.discover() if d.name.casefold() in names), None)
        except Exception:
            return None

    def _own_engine_exe(self):
        """PSRelay's own engine, if it's chosen and in this copy."""
        if self.cfg.stream.normalised().engine != "psrelay":
            return None
        from . import engine

        return engine.find_engine()

    def _start_own_engine_psn(self, duid: str) -> None:
        """PSRelay's engine through PSN: works from anywhere, no home network needed."""
        from . import engine, psn

        acc = self.psn_account
        if not acc:
            self._fail("Sign in to PSN (Settings → Consoles & Pairing) to connect from outside your home network.")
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
        except psn.PSNError as e:
            self._fail(str(e))
            return
        if not duid:
            self._fail(f"{self.console.name} isn't on your PSN account, or Remote Play is off on it (PS5: Settings → System → Remote Play).")
            return
        self._step(4, "Finding your PS5 through PSN. This takes a few seconds longer than at home.")
        wd = self.cfg.watchdog.normalised()
        wd.handshake_timeout_s = max(wd.handshake_timeout_s, self.AWAY_HANDSHAKE_S)

        def details():  # fresh PSN token for every (re)start
            return engine.psn_config(psn.ensure_fresh(self.psn_account), duid, self.cfg.stream, self._engine_extra())

        self._launch(engine.build_command(self._own_engine_exe()), wd, stdin_text=details)

    def _psn_duid(self, psn, acc) -> str:
        """The console's PSN device ID, matched by name on the account's console list."""
        names = {self.console.nickname.casefold(), self.console.name.casefold()}
        for c in psn.list_consoles(acc.auth_token):
            if c.get("remote_play") and c["name"].casefold() in names:
                return c["duid"]
        return ""

    def _start_psn_only(self, store, network) -> None:
        """A console added from the PSN account: it has no LAN address, so connect through PSN."""
        if not self.psn_account:
            self._fail("This console was added through PSN. Sign in to PSN again in Settings → Consoles & Pairing to connect to it.")
            return
        if not self.psn_account.remote_ready:
            self._fail(self.RESIGN)
            return
        # chiaki-ng hides a PSN console that it also finds on the local
        # network, so at home it has to be paired on the network once (which
        # is also the fastest way to play there).
        here = next((d for d in network.discover() if d.name == self.console.nickname), None)
        if here is not None:
            self.on_event({"type": "pair_on_lan", "host": here.host, "name": self.console.name, "nickname": self.console.nickname})
            self._fail(f"{self.console.name} is on this network. Link it once with the code from the PS5 for the fastest connection at home.")
            return
        host = self._registered_host()
        if not host or len(host.get("mac", b"")) != 6:
            try:
                chiaki.add_psn_console(self.console.nickname, self.console.duid)
            except OSError as e:
                self._fail(f"Couldn't set up the console for the streaming engine: {e}")
                return
            host = self._registered_host()
        if not host:
            self._fail("The streaming engine doesn't know this console. Remove it and add it again from Pair a Console.")
            return
        self.mode = "away"
        self.on_event({"type": "route", "mode": "away"})
        self._start_away(store, host)

    def _registered_host(self) -> dict | None:
        return next((h for h in chiaki.registered_hosts() if h["nickname"] == self.console.nickname), None)

    def _start_away(self, store, host: dict) -> None:
        """Connect through PSN with chiaki-ng's own auto-connect."""
        from . import psn

        self._step(3)
        if not self.psn_account.remote_ready:
            self._fail(self.RESIGN)
            return
        try:
            acc = psn.ensure_fresh(self.psn_account)
            chiaki.write_psn(store, acc.account_id, acc.auth_token, acc.refresh_token, acc.expires_at)
        except psn.PSNError as e:
            self._fail(str(e))
            return
        self._step(4, "Finding your PS5 through PSN. This takes a few seconds longer than at home.")
        self._store = store
        self._away_restore = chiaki.prepare_away(store, host["mac"])
        wd = self.cfg.watchdog.normalised()
        wd.handshake_timeout_s = max(wd.handshake_timeout_s, self.AWAY_HANDSHAKE_S)
        self._launch(chiaki.build_away_command(self.exe, self.cfg), wd)

    def _launch(self, cmd: list[str], wd_settings, stdin_text=None) -> None:
        """stdin_text: a string, or a function returning one (called on every (re)start)."""
        name = "engine" if self.engine == "psrelay" else "chiaki"
        self.report.engine, self.report.route = self.engine, self.mode
        from .applog import log

        log.info("Starting %s for %s (%s)", "PSRelay's engine" if self.engine == "psrelay" else "chiaki-ng", self.console.name,
                 "through PSN" if self.mode == "away" else "home network")
        log_path = app_dir() / "logs" / f"{name}-{datetime.now():%Y%m%d}.log"
        traffic = AdapterTraffic(self.console.host)
        self.watchdog = Watchdog(
            wd_settings,
            launch=lambda: ChiakiProcess(cmd, log_path, self.cfg.raise_stream_priority, traffic,
                                         stdin_text() if callable(stdin_text) else stdin_text,
                                         on_line=self._engine_line),
            kill=kill_tree,
            on_change=self._on_watchdog,
            video_signal_only=self.mode == "away" or not self.console.host,
        )
        self.watchdog.start()
        self.watchdog.run_in_background()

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
            if network.console_awake(self.console.host) is True:
                time.sleep(1.5)  # let Remote Play finish starting on the console
                return
            if time.monotonic() - last_send > 5:
                network.send_wakeup(self.console.host, cred)  # UDP can be lost: resend
                last_send = time.monotonic()
            time.sleep(1.0)
        self.on_event({"type": "notice", "level": "warn", "text": "Your PS5 didn't wake within 30 s. Trying to connect anyway."})

    def _engine_extra(self) -> dict:
        """Engine settings that aren't stream settings."""
        return {"menu_hold_ms": int(self.cfg.ps_long_press_ms or 600),
                "overlay": OVERLAY_MODES.index(self.cfg.stream.normalised().overlay)}

    def set_overlay(self, mode: str) -> None:
        """Show or hide the performance strip during the stream."""
        h = self.watchdog.handle if self.watchdog else None
        if h is not None and hasattr(h, "send") and mode in OVERLAY_MODES:
            h.send(f"OVERLAY {OVERLAY_MODES.index(mode)}")

    def _engine_line(self, line: str) -> None:
        if line.strip() == "MENU":  # Options or PS held: PSRelay's Control Center
            self.on_event({"type": "menu"})
            return
        self.report.feed_line(line)
        # PSRelay's engine says what it's doing while connecting through PSN.
        if line.startswith("STATUS ") and self.watchdog and self.watchdog.status.state == State.STARTING:
            self._step(4, line[7:].strip())

    def _on_watchdog(self, st: Status) -> None:
        self.report.on_watchdog(st.state.value, st.reason, st.inbound_kbps, st.recoveries)
        if st.state in (State.STOPPED, State.FAILED) and st.kbps_n:
            self.report.kbps = [st.kbps_sum / st.kbps_n]
        from .applog import log

        log.info("Stream %s: %s", st.state.value, st.reason)
        if st.state == State.STREAMING:
            self._step(5)
            set_own_priority(background=True)
        elif st.state in (State.STOPPED, State.FAILED):
            set_own_priority(background=False)
            self._restore_away()
        evt = {"type": "watchdog", **st.as_dict()}
        if st.state in (State.STOPPED, State.FAILED):
            evt["ending"] = self.report.ending().as_dict()
        self.on_event(evt)

    def _fail(self, text: str) -> None:
        from .applog import log

        log.warning("Couldn't start the stream: %s", text)
        self.report.on_watchdog("failed", text, 0, 0)
        self.on_event({"type": "watchdog", "state": State.FAILED.value, "reason": text, "recoveries": 0, "inbound_kbps": 0,
                       "ending": self.report.ending().as_dict()})

    def reconnect(self) -> None:
        """Manual reconnect from the Control Center (also applies new settings)."""
        if self.watchdog is None:
            return
        wd = self.watchdog
        if wd.handle is not None:
            kill_tree(wd.handle)
            wd.handle = None
        if self.exe is not None:
            chiaki.apply_stream_settings(chiaki.detect_store(self.exe), self.cfg.stream)
        wd.start()
        if wd._thread is None or not wd._thread.is_alive():
            wd.run_in_background()

    def _restore_away(self) -> None:
        if self._away_restore is not None and self._store is not None:
            try:
                chiaki.restore_away(self._store, self._away_restore)
            except Exception:
                pass
            self._away_restore = None

    def stop(self) -> None:
        self.report.user_stopped = True
        if self.watchdog is not None:
            self.watchdog.stop_by_user()
            self.watchdog.shutdown()
        set_own_priority(background=False)
        self._restore_away()

    @property
    def active(self) -> bool:
        return self.watchdog is not None and self.watchdog.status.state in (
            State.STARTING,
            State.STREAMING,
            State.RECOVERING,
        )


def wait_for(predicate, timeout: float, interval: float = 0.05) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()
