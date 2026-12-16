"""Controller settings PSRelay hands to chiaki-ng, from chiaki-ng 1.10.1's source.

* Touchpad from D-pad (settings/dpad_touch_*) and chiaki-ng's in-stream menu
  (settings/stream_menu_*): each combination is up to 4 buttons, stored as
  "button value" where value N means chiaki-ng button bit 1 << (N-1)
  (gui/src/qmlbackend.cpp getStreamShortcut, streamsession.cpp), 0 = unused.
* Button remapping (controller_mappings array): per controller, keyed by
  "0xVVVV:0xPPPP", the SDL GameController mapping string without its GUID,
  i.e. "<name>,a:b0,b:b1,..." (QmlBackend::controllerMappingApply). chiaki-ng
  applies it with SDL_GameControllerAddMapping, so remapping happens inside
  chiaki-ng's own input path: nothing extra between the pad and the stream.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field

# chiaki-ng button values (bit index + 1), lib/include/chiaki/controller.h
BUTTONS = {
    "cross": 1, "circle": 2, "square": 3, "triangle": 4,
    "left": 5, "right": 6, "up": 7, "down": 8,
    "l1": 9, "r1": 10, "l3": 11, "r3": 12,
    "options": 13, "share": 14, "touchpad": 15, "ps": 16,
}
BUTTON_LABEL = {
    "cross": "Cross", "circle": "Circle", "square": "Square", "triangle": "Triangle",
    "left": "Left", "right": "Right", "up": "Up", "down": "Down",
    "l1": "L1", "r1": "R1", "l3": "L3", "r3": "R3",
    "options": "Options", "share": "Create", "touchpad": "Touchpad", "ps": "PS",
}

# Combinations offered in Settings. Few, and none that games commonly use.
TOUCHPAD_COMBOS = {
    "l1_r1_up": ("l1", "r1", "up"),  # chiaki-ng's default
    "l1_r1_l3": ("l1", "r1", "l3"),
    "share_up": ("share", "up"),
}
MENU_COMBOS = {
    "l1_r1_l3_r3": ("l1", "r1", "l3", "r3"),  # chiaki-ng's default
    "share_options": ("share", "options"),
}


def combo_values(names) -> list[int]:
    vals = [BUTTONS[n] for n in names][:4]
    return vals + [0] * (4 - len(vals))


def combo_label(names) -> str:
    return " + ".join(BUTTON_LABEL[n] for n in names)


@dataclass
class ControlsSettings:
    touchpad_enabled: bool = True
    touchpad_combo: str = "l1_r1_up"
    touchpad_speed: int = 30  # chiaki-ng dpad_touch_increment (default 30)
    chiaki_menu_enabled: bool = False  # PSRelay's Control Center is the menu
    chiaki_menu_combo: str = "l1_r1_l3_r3"
    control_center: str = "ps_hold"  # or "view_menu_hold" (Xbox: Windows takes the Xbox button)

    def normalised(self) -> "ControlsSettings":
        d = ControlsSettings()
        return ControlsSettings(
            touchpad_enabled=bool(self.touchpad_enabled),
            touchpad_combo=self.touchpad_combo if self.touchpad_combo in TOUCHPAD_COMBOS else d.touchpad_combo,
            touchpad_speed=max(10, min(80, int(self.touchpad_speed or d.touchpad_speed))),
            chiaki_menu_enabled=bool(self.chiaki_menu_enabled),
            chiaki_menu_combo=self.chiaki_menu_combo if self.chiaki_menu_combo in MENU_COMBOS else d.chiaki_menu_combo,
            control_center=self.control_center if self.control_center in ("ps_hold", "view_menu_hold") else d.control_center,
        )


def to_chiaki_values(c: ControlsSettings) -> dict[str, object]:
    c = c.normalised()
    out: dict[str, object] = {
        "settings/dpad_touch_enabled": bool(c.touchpad_enabled),
        "settings/dpad_touch_increment": int(c.touchpad_speed),
        "settings/stream_menu_enabled": bool(c.chiaki_menu_enabled),
    }
    for i, v in enumerate(combo_values(TOUCHPAD_COMBOS[c.touchpad_combo]), 1):
        out[f"settings/dpad_touch_shortcut{i}"] = v
    for i, v in enumerate(combo_values(MENU_COMBOS[c.chiaki_menu_combo]), 1):
        out[f"settings/stream_menu_shortcut{i}"] = v
    return out


def apply(store, c: ControlsSettings) -> None:
    for k, v in to_chiaki_values(c).items():
        # QSettings stores bools as the strings "true"/"false"
        store.write(k, ("true" if v else "false") if isinstance(v, bool) else v)


# ---------------------------------------------------------------------------
# Button remapping
# ---------------------------------------------------------------------------
# PlayStation button -> SDL GameController element name.
SDL_NAME = {
    "cross": "a", "circle": "b", "square": "x", "triangle": "y",
    "l1": "leftshoulder", "r1": "rightshoulder", "l2": "lefttrigger", "r2": "righttrigger",
    "l3": "leftstick", "r3": "rightstick", "options": "start", "share": "back",
    "ps": "guide", "touchpad": "touchpad",
    "up": "dpup", "down": "dpdown", "left": "dpleft", "right": "dpright",
}
REMAPPABLE = ["cross", "circle", "square", "triangle", "l1", "r1", "l2", "r2", "l3", "r3", "options", "share", "touchpad", "up", "down", "left", "right"]
META_KEYS = ("platform", "crc", "type", "hint")


def vidpid_from_guid(guid_hex: str) -> str | None:
    """SDL2 joystick GUID -> chiaki-ng's "0xVVVV:0xPPPP" (little-endian words 2 and 4)."""
    try:
        g = bytes.fromhex(guid_hex)
    except ValueError:
        return None
    if len(g) != 16:
        return None
    vendor = int.from_bytes(g[4:6], "little")
    product = int.from_bytes(g[8:10], "little")
    if not vendor and not product:
        return None
    return f"0x{vendor:04x}:0x{product:04x}"


def parse_mapping(mapping: str) -> tuple[str, dict[str, str]]:
    """SDL mapping "<guid>,<name>,k:v,..." or chiaki-ng's "<name>,k:v,..." -> (name, {k: v})."""
    parts = [p for p in mapping.split(",") if p]
    if parts and len(parts[0]) == 32 and all(c in "0123456789abcdefABCDEF" for c in parts[0]):
        parts = parts[1:]
    name = parts[0] if parts else "Controller"
    pairs = {}
    for p in parts[1:]:
        if ":" in p:
            k, v = p.split(":", 1)
            pairs[k] = v
    return name, pairs


def build_mapping(name: str, pairs: dict[str, str]) -> str:
    """chiaki-ng's stored form: name, then pairs in key order (it uses a QMap)."""
    return name + "".join(f",{k}:{pairs[k]}" for k in sorted(pairs))


def remap(pairs: dict[str, str], ps_button: str, physical: str) -> dict[str, str]:
    """Point `ps_button` at `physical` (e.g. "b3", "h0.1"); whatever used it gets the old input."""
    key = SDL_NAME[ps_button]
    out = dict(pairs)
    old = out.get(key)
    for k, v in pairs.items():
        if v == physical and k != key and k not in META_KEYS:
            if old is not None:
                out[k] = old
            else:
                out.pop(k)
    out[key] = physical
    return out


def physical_for_raw(default: dict[str, str], raw: str) -> str | None:
    """Which physical button made `raw` ("b1", "h0.1", "a4"), read through the pad's default layout."""
    for ps in REMAPPABLE + ["ps"]:
        if default.get(SDL_NAME[ps]) == raw:
            return ps
    return None


def sends_by_button(default: dict[str, str], current: dict[str, str]) -> dict[str, str | None]:
    """For each physical button (named by its default job), the PlayStation button it sends now.

    Read per physical button, not per PlayStation button: after a loop of three
    or more changes the two readings differ, and only this one matches what the
    player presses (v2.18).
    """
    by_raw = {v: k for k, v in current.items() if k not in META_KEYS}
    el_to_ps = {SDL_NAME[ps]: ps for ps in REMAPPABLE}
    out: dict[str, str | None] = {}
    for ps in REMAPPABLE:
        raw = default.get(SDL_NAME[ps])
        if not raw:
            continue  # this pad has no such input (e.g. no touchpad on Xbox)
        out[ps] = el_to_ps.get(by_raw.get(raw, ""))
    return out


def all_mappings(root_path: str = r"Software\Chiaki\Chiaki") -> list[tuple[str, str]]:
    """Every saved remap as (vidpid, mapping), for PSRelay's engine to apply."""
    if sys.platform != "win32":
        return []
    import winreg

    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root_path + r"\controller_mappings") as root:
            size = int(winreg.QueryValueEx(root, "size")[0])
            for i in range(1, size + 1):
                try:
                    with winreg.OpenKey(root, str(i)) as k:
                        out.append((str(winreg.QueryValueEx(k, "vidpid")[0]), str(winreg.QueryValueEx(k, "controller_mapping")[0])))
                except OSError:
                    continue
    except OSError:
        pass
    return out


def load_mapping(vidpid: str, root_path: str = r"Software\Chiaki\Chiaki") -> str | None:
    """chiaki-ng's saved remap for this controller, if any."""
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root_path + r"\controller_mappings") as root:
            size = int(winreg.QueryValueEx(root, "size")[0])
            for i in range(1, size + 1):
                with winreg.OpenKey(root, str(i)) as k:
                    if str(winreg.QueryValueEx(k, "vidpid")[0]) == vidpid:
                        return str(winreg.QueryValueEx(k, "controller_mapping")[0])
    except OSError:
        return None
    return None


def save_mapping(vidpid: str, mapping: str | None, root_path: str = r"Software\Chiaki\Chiaki") -> None:
    """Add/replace (or with mapping=None remove) chiaki-ng's controller_mappings entry."""
    if sys.platform != "win32":
        raise OSError("Saving controller mappings is only supported on Windows")
    import winreg

    from .chiaki import qt_reg_encode

    base = root_path + r"\controller_mappings"
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, base, 0, winreg.KEY_READ | winreg.KEY_WRITE) as root:
        try:
            size = int(winreg.QueryValueEx(root, "size")[0])
        except OSError:
            size = 0
        entries = []
        for i in range(1, size + 1):
            try:
                with winreg.OpenKey(root, str(i)) as k:
                    entries.append((str(winreg.QueryValueEx(k, "vidpid")[0]), str(winreg.QueryValueEx(k, "controller_mapping")[0])))
            except OSError:
                continue
        entries = [e for e in entries if e[0] != vidpid]
        if mapping is not None:
            entries.append((vidpid, mapping))
        # Rewrite the whole array, as QSettings::beginWriteArray does.
        for i in range(1, max(size, len(entries)) + 1):
            try:
                winreg.DeleteKey(root, str(i))
            except OSError:
                pass
        for i, (vp, m) in enumerate(entries, 1):
            with winreg.CreateKeyEx(root, str(i), 0, winreg.KEY_WRITE) as k:
                for name, value in (("vidpid", vp), ("controller_mapping", m)):
                    kind, data = qt_reg_encode(value)
                    winreg.SetValueEx(k, name, 0, kind, data)
        winreg.SetValueEx(root, "size", 0, 4, len(entries))
