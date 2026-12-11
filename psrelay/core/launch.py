"""v2.3: opening a chosen game after the stream starts ("get you there").

Remote Play has no "start this game" command, so PSRelay does what you would:
once the picture is up, it presses buttons on the console's own home screen.
It only presses where it can be sure of the screen:

- The console was in rest mode and PSRelay woke it: the console starts on its
  home screen with the last-played game focused, and recently played games
  follow it in the same order as PSN's list. The last-played game gets one
  Cross; any other gets Right presses up to it and stops there, so you press
  Cross yourself (the user's choice: start by itself only for the first tile).
- Anything else (already on, through PSN, a game already running): no
  presses, just a note saying what to do.

Every press is visible in the stream, any button on your controller hands
control back at once (the engine reports TAKEOVER), and a running game is
never closed. After a Cross on the home network, the console's discovery reply
says whether the right game started.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

SETTLE_S = 6.0  # after the first picture of a fresh wake: the home screen finishes appearing
STEP_S = 0.45  # between presses: the console's focus animation
CONFIRM_S = 15.0  # after Cross: time for the game to start before checking


def norm(name: str) -> str:
    from .library import norm as _n

    return _n(name)


@dataclass
class Plan:
    presses: list[str] = field(default_factory=list)  # engine button names, in order
    note_before: str = ""
    note_after: str = ""
    confirm: bool = False  # check the running game afterwards (home network)
    why: str = ""  # for the log


def make_plan(target: dict, woke: bool | None, running: str, at_home: bool) -> Plan:
    """What to do for `target` ({name, home_pos}). woke: True when PSRelay
    woke the console from rest for this stream, False when it was already on,
    None when unknown (through PSN). running: the game the console said it was
    running before the stream ("" none or unknown)."""
    name = target.get("name") or "your game"
    pos = target.get("home_pos")
    if running and norm(running) == norm(name):
        return Plan(note_before=f"{name} is already running.", why="already running")
    if running:
        return Plan(note_before=f"{running} is running on the console. To switch to {name}, close it from the console's home screen first.",
                    why="another game running")
    if woke is not True:
        return Plan(note_before=f"To open {name}, pick it on the console's home screen.",
                    why="console was already on" if woke is False else "state unknown through PSN")
    if pos == 0:
        return Plan(presses=["CROSS"], note_before=f"Opening {name}. Press any button to take over.", confirm=at_home, why="last played: Cross")
    if isinstance(pos, int) and 0 < pos < 8:
        return Plan(presses=["RIGHT"] * pos, note_before=f"Moving to {name}. Press any button to take over.",
                    note_after=f"{name} should be highlighted. Press Cross to start it.", why=f"moved right x{pos}")
    return Plan(note_before=f"{name} is further back: open the Game Library on the console's home screen.", why="not in the recent row")


class LaunchAssist:
    """Runs a Plan once the first picture is up. send(cmd) talks to the engine;
    probe() returns the console's running game name ("" none, None unknown)."""

    def __init__(self, target: dict, send, probe=None, log=None, sleep=time.sleep):
        self.target = target
        self.send = send
        self.probe = probe
        self.log = log
        self.sleep = sleep
        self.woke: bool | None = None
        self.running = ""
        self.at_home = False
        self.taken_over = threading.Event()
        self.done = False
        self._started = False

    def _log(self, msg: str) -> None:
        if self.log:
            self.log(msg)

    def on_first_frame(self) -> None:
        if self._started:
            return  # a reconnect's first frame: never press again
        self._started = True
        threading.Thread(target=self.run, name="launch-assist", daemon=True).start()

    def run(self) -> None:
        p = make_plan(self.target, self.woke, self.running, self.at_home)
        self._log(f"Launch: {p.why}")
        try:
            if p.presses:
                self.send("ASSIST 1")  # the engine reports TAKEOVER on any real button
                self.sleep(SETTLE_S)
            if p.note_before:
                self.send("NOTE " + p.note_before)
            for b in p.presses:
                if self.taken_over.is_set():
                    self._log("Launch: you took over, stopped")
                    return
                self.send(f"PRESS {b} 120")
                self.sleep(STEP_S)
            if p.presses and self.taken_over.is_set():
                return
            if p.note_after:
                self.send("NOTE " + p.note_after)
            if p.confirm and self.probe:
                self.sleep(CONFIRM_S)
                now = self.probe()
                if now is not None and not self.taken_over.is_set():
                    ok = norm(now) == norm(self.target.get("name", ""))
                    self._log(f"Launch: {'started' if ok else 'another game is running' if now else 'nothing running yet'}")
                    # Nothing running yet can just be a slow start: only a
                    # different game is a sure miss.
                    if now and not ok:
                        self.send("NOTE That didn't open " + self.target.get("name", "the game") + ". Pick it on the console's home screen.")
        finally:
            self.send("ASSIST 0")
            self.done = True
