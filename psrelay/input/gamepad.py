"""DualSense / gamepad reader that turns raw input into menu actions.

It runs on its own thread using SDL2 (via pygame-ce) and keeps reading while
chiaki-ng has focus, which is how the long-press PS gesture can open the
Control Center over a live stream.

Actions emitted (strings): up, down, left, right, cross, circle, square,
triangle, l1, r1, l2, r2, options, ps (short press), ps_long (held >= threshold).

Mapping follows SDL's GameController layout, which matches the PS face:
A = Cross (bottom), B = Circle (right), X = Square (left), Y = Triangle (top).
"""

from __future__ import annotations

import os
import threading
import time
from typing import Callable

# Must be set before SDL initialises.
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
# Stay out of chiaki-ng's way: PSRelay never drives rumble, LEDs or haptics.
os.environ.setdefault("SDL_JOYSTICK_HIDAPI_PS5_RUMBLE", "0")
os.environ.setdefault("SDL_JOYSTICK_HIDAPI_PS5_PLAYER_LED", "0")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
# Map Nintendo pads by position, not label, so "confirm" is always the bottom button.
os.environ.setdefault("SDL_GAMECONTROLLER_USE_BUTTON_LABELS", "0")

STICK_DEADZONE = 0.55
REPEAT_DELAY_S = 0.38
REPEAT_RATE_S = 0.11

def controller_family(name: str) -> str:
    """Which button artwork to show: 'ps5', 'ps4', 'xbox', 'switch' or 'generic'."""
    n = (name or "").lower()
    if "dualsense" in n or "ps5" in n:
        return "ps5"
    if "dualshock" in n or "ps4" in n or "ps3" in n or n.strip() == "wireless controller":
        return "ps4"
    if "xbox" in n or "xinput" in n or "x-box" in n:
        return "xbox"
    if "nintendo" in n or "switch" in n or "joy-con" in n:
        return "switch"
    return "generic"


def _log(msg: str, *args):
    try:
        import logging

        logging.getLogger("psrelay").info(msg, *args)
    except Exception:
        pass


POWER_TO_PCT = {"empty": 5, "low": 20, "medium": 55, "full": 100, "max": 100, "wired": None}


class StickRepeater:
    """Turns a held stick or D-pad direction into first-press + auto-repeat."""

    def __init__(self, delay=REPEAT_DELAY_S, rate=REPEAT_RATE_S):
        self.delay, self.rate = delay, rate
        self.held: str | None = None
        self.next_fire = 0.0

    def update(self, direction: str | None, now: float) -> str | None:
        if direction != self.held:
            self.held = direction
            if direction is None:
                return None
            self.next_fire = now + self.delay
            return direction
        if direction is not None and now >= self.next_fire:
            self.next_fire = now + self.rate
            return direction
        return None


def stick_direction(x: float, y: float, deadzone: float = STICK_DEADZONE) -> str | None:
    if max(abs(x), abs(y)) < deadzone:
        return None
    if abs(x) > abs(y):
        return "right" if x > 0 else "left"
    return "down" if y > 0 else "up"


class PSButtonGesture:
    """Short press vs long press on the PS button."""

    def __init__(self, long_ms: int):
        self.long_s = long_ms / 1000
        self.down_at: float | None = None
        self.fired_long = False

    def press(self, now: float):
        self.down_at, self.fired_long = now, False

    def poll(self, now: float) -> str | None:
        if self.down_at is not None and not self.fired_long and now - self.down_at >= self.long_s:
            self.fired_long = True
            return "ps_long"
        return None

    def release(self, now: float) -> str | None:
        if self.down_at is None:
            return None
        fired, self.down_at = self.fired_long, None
        return None if fired else "ps"


class Gamepad:
    def __init__(self, on_action: Callable[[str], None], long_press_ms: int = 600):
        self.on_action = on_action
        self.ps = PSButtonGesture(long_press_ms)
        self.battery: dict = {"connected": False, "pct": None, "wired": False, "name": "", "family": "ps5"}
        self.on_controller: Callable[[dict], None] | None = None  # called when the pad changes
        self.streaming = False  # while True: only the PS gesture is reported
        self.control_center = "ps_hold"  # or "view_menu_hold" (Xbox: Windows keeps the Xbox button)
        self.capture: Callable[[str], None] | None = None  # set while remapping: gets "b3", "h0.1", "a4"
        self._swallow_until = 0.0  # after a capture, its own press must not also act on the menu
        self.info: dict = {}  # name, guid, mapping of the active controller
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self._run, name="psrelay-gamepad", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _emit(self, action: str | None):
        if action and (not self.streaming or action.startswith("ps")):
            try:
                self.on_action(action)
            except Exception:
                pass

    def _run(self):
        t0 = time.monotonic()
        try:
            import pygame
            from pygame._sdl2 import controller
        except Exception:
            return  # no controller support; keyboard still works
        pygame.display.init()  # event queue needs the video subsystem; no window is created
        controller.init()
        # v2.23: how long the reader took to come up, so a slow start shows
        # in the app log ("the controller did nothing for a few seconds").
        _log("Controller reader ready in %d ms", (time.monotonic() - t0) * 1000)
        first_pad = True
        B = {
            pygame.CONTROLLER_BUTTON_A: "cross",
            pygame.CONTROLLER_BUTTON_B: "circle",
            pygame.CONTROLLER_BUTTON_X: "square",
            pygame.CONTROLLER_BUTTON_Y: "triangle",
            pygame.CONTROLLER_BUTTON_LEFTSHOULDER: "l1",
            pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: "r1",
            pygame.CONTROLLER_BUTTON_START: "options",
        }
        DPAD = {
            pygame.CONTROLLER_BUTTON_DPAD_UP: "up",
            pygame.CONTROLLER_BUTTON_DPAD_DOWN: "down",
            pygame.CONTROLLER_BUTTON_DPAD_LEFT: "left",
            pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "right",
        }
        pads: dict[int, object] = {}
        dpad_held: set[str] = set()
        combo = PSButtonGesture(self.ps.long_s * 1000)  # View + Menu held together
        held: set[int] = set()
        axis_rest: dict[tuple, float] = {}
        rep = StickRepeater()
        triggers: set[str] = set()
        last_battery = 0.0

        while not self._stop.is_set():
            now = time.monotonic()
            for ev in pygame.event.get():
                # Remapping: report the next raw input as SDL mapping syntax.
                # A pad leaving or arriving still counts while listening (the
                # page listens until a press, so a pad can sleep meanwhile).
                if self.capture is not None and ev.type not in (pygame.CONTROLLERDEVICEADDED, pygame.CONTROLLERDEVICEREMOVED):
                    raw = None
                    if ev.type == pygame.JOYBUTTONDOWN:
                        raw = f"b{ev.button}"
                    elif ev.type == pygame.JOYHATMOTION and ev.value != (0, 0):
                        raw = f"h{ev.hat}." + str({(0, 1): 1, (1, 0): 2, (0, -1): 4, (-1, 0): 8}.get(tuple(ev.value), 1))
                    elif ev.type == pygame.JOYAXISMOTION:
                        rest = axis_rest.setdefault((ev.instance_id, ev.axis), ev.value)
                        if abs(ev.value - rest) > 1.2:  # a trigger pulled all the way
                            raw = f"a{ev.axis}"
                    if raw:
                        cb, self.capture = self.capture, None
                        self._swallow_until = now + 0.35
                        try:
                            cb(raw)
                        except Exception:
                            pass
                    continue
                if now < self._swallow_until and ev.type in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP, pygame.CONTROLLERAXISMOTION):
                    continue  # the press that was just captured: it found a button, it isn't a menu press
                if ev.type == pygame.CONTROLLERDEVICEADDED:
                    try:
                        c = controller.Controller(ev.device_index)
                        pads[c.as_joystick().get_instance_id()] = c
                        if first_pad:
                            first_pad = False
                            _log("Controller found %d ms after start: %s", (now - t0) * 1000, c.as_joystick().get_name())
                    except Exception:
                        pass
                    self._read_battery(pads, announce=True)
                elif ev.type == pygame.CONTROLLERDEVICEREMOVED:
                    pads.pop(ev.instance_id, None)
                    self._read_battery(pads, announce=True)
                elif ev.type == pygame.CONTROLLERBUTTONDOWN:
                    held.add(ev.button)
                    if self.control_center == "view_menu_hold" and {pygame.CONTROLLER_BUTTON_BACK, pygame.CONTROLLER_BUTTON_START} <= held:
                        combo.press(now)
                    if ev.button == pygame.CONTROLLER_BUTTON_GUIDE:
                        self.ps.press(now)
                    elif ev.button in DPAD:
                        dpad_held.add(DPAD[ev.button])
                    else:
                        self._emit(B.get(ev.button))
                elif ev.type == pygame.CONTROLLERBUTTONUP:
                    held.discard(ev.button)
                    if ev.button in (pygame.CONTROLLER_BUTTON_BACK, pygame.CONTROLLER_BUTTON_START):
                        combo.release(now)
                    if ev.button == pygame.CONTROLLER_BUTTON_GUIDE:
                        self._emit(self.ps.release(now))
                    elif ev.button in DPAD:
                        dpad_held.discard(DPAD[ev.button])

            self._emit(self.ps.poll(now))
            if self.control_center == "view_menu_hold":
                self._emit(combo.poll(now))  # "ps_long" when View + Menu are held

            direction = next(iter(dpad_held), None)
            if direction is None and pads:
                c = next(iter(pads.values()))
                try:
                    x = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767
                    y = c.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
                    direction = stick_direction(x, y)
                except Exception:
                    pass
            self._emit(rep.update(direction, now))

            # v1.88: L2 / R2 jump to the top / bottom of a settings list
            # (UX laws: Fitts's law, in D-pad presses). Triggers are axes, so
            # a press is a pull past 60%, released below 30%.
            if pads and not self.streaming:
                c = next(iter(pads.values()))
                for axis, name in ((pygame.CONTROLLER_AXIS_TRIGGERLEFT, "l2"), (pygame.CONTROLLER_AXIS_TRIGGERRIGHT, "r2")):
                    try:
                        v = c.get_axis(axis) / 32767
                    except Exception:
                        continue
                    if v > 0.6 and name not in triggers:
                        triggers.add(name)
                        self._emit(name)
                    elif v < 0.3:
                        triggers.discard(name)

            if now - last_battery > 5:
                last_battery = now
                self._read_battery(pads)

            # 120 Hz in menus for crisp navigation. While streaming the engine
            # reads the controller itself and PSRelay ignores every button here
            # (the Control Center opens from the engine), so 4 Hz is plenty to
            # keep the event queue drained and the battery level fresh.
            self._stop.wait(1 / 4 if self.streaming else 1 / 120)

    def _read_battery(self, pads, announce: bool = False):
        before = (self.battery.get("connected"), self.battery.get("name"))
        if not pads:
            self.battery = {"connected": False, "pct": None, "wired": False, "name": "", "family": self.battery.get("family", "ps5")}
        else:
            c = next(iter(pads.values()))
            try:
                js = c.as_joystick()
                level = js.get_power_level()
                name = js.get_name()
                try:
                    guid = js.get_guid()
                except Exception:
                    guid = ""
                try:
                    mapping = c.get_mapping()
                except Exception:
                    mapping = {}
                self.info = {"name": name, "guid": guid, "mapping": mapping}
                self.battery = {
                    "connected": True,
                    "pct": POWER_TO_PCT.get(level),
                    "wired": level == "wired",
                    "name": name,
                    "family": controller_family(name),
                }
            except Exception:
                self.battery = {"connected": True, "pct": None, "wired": False, "name": "", "family": "generic"}
        if announce and self.on_controller and (self.battery.get("connected"), self.battery.get("name")) != before:
            try:
                self.on_controller(dict(self.battery))
            except Exception:
                pass
