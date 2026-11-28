"""Everything PSRelay knows about chiaki-ng: where it lives, how to start a
stream with it, and how to write its stream settings before launch.

chiaki-ng has no command-line flags for bitrate, resolution, FPS or codec;
those live in its Qt settings store. So PSRelay writes them there just before
it launches `chiaki stream <nickname> <host>`, and keeps a backup of whatever
was there before.

The exact setting key names are kept in one table (SETTING_KEYS) because they
are the part most likely to differ between chiaki-ng versions. Run
`python -m psrelay --dump-chiaki-settings` on your PC to see the keys your
installed version actually uses.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from configparser import RawConfigParser
from pathlib import Path
from typing import Protocol

from .config import AppConfig, Console, StreamSettings, app_dir

EXE_NAMES = ("chiaki.exe", "chiaki-ng.exe") if sys.platform == "win32" else ("chiaki", "chiaki-ng")

# Qt group "settings". chiaki-ng splits stream settings by local/remote and
# PS4/PS5; older chiaki used one unsplit key. Writing both is harmless: each
# version reads only the keys it knows.
SETTING_KEYS = {
    "resolution": ("resolution_local_ps5", "resolution"),
    "fps": ("fps_local_ps5", "fps"),
    "bitrate": ("bitrate_local_ps5", "bitrate"),
    "codec": ("codec_local_ps5", "codec"),
    "hw_decoder": ("hw_decoder",),
}
SETTINGS_GROUP = "settings"


# ---------------------------------------------------------------------------
# Locating the executable
# ---------------------------------------------------------------------------
def candidate_dirs() -> list[Path]:
    dirs: list[Path] = []
    if getattr(sys, "frozen", False):  # bundled next to PSRelay.exe
        dirs.append(Path(sys.executable).parent / "chiaki-ng")
    dirs.append(Path(__file__).resolve().parents[2] / "vendor" / "chiaki-ng")
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root:
            dirs += [Path(root) / "chiaki-ng", Path(root) / "Programs" / "chiaki-ng", Path(root) / "Chiaki"]
    return dirs


def bundled_dir() -> Path | None:
    """Where the release zip puts chiaki-ng: PSRelay/chiaki-ng/ next to PSRelay.exe."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "chiaki-ng"
    return None


def is_bundled(exe: Path | None) -> bool:
    b = bundled_dir()
    return bool(exe and b and b in Path(exe).resolve().parents)


def find_chiaki(configured: str = "") -> Path | None:
    if configured:
        p = Path(configured).expanduser()
        if p.is_dir():
            for name in EXE_NAMES:
                if (p / name).is_file():
                    return p / name
        return p if p.is_file() else None
    for d in candidate_dirs():
        for name in EXE_NAMES:
            if (d / name).is_file():
                return d / name
        # A portable zip may unpack into one extra folder level.
        if d.is_dir():
            for sub in sorted(p for p in d.iterdir() if p.is_dir()):
                for name in EXE_NAMES:
                    if (sub / name).is_file():
                        return sub / name
    for name in EXE_NAMES:
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------
def build_stream_command(exe: Path, console: Console, cfg: AppConfig) -> list[str]:
    cmd = [str(exe), "stream", console.nickname, console.host]
    cmd += [a for a in cfg.chiaki_extra_args if a]
    if cfg.exit_on_stream_end and "--exit-app-on-stream-exit" not in cmd:
        cmd.append("--exit-app-on-stream-exit")
    return cmd


_LIST_JUNK = re.compile(r"^\s*(\[|qt\.|warning|info|debug)", re.IGNORECASE)


def list_registered(exe: Path, timeout: float = 6.0) -> list[str]:
    """Nicknames chiaki-ng has registered (`chiaki list`). Empty list on failure."""
    try:
        out = subprocess.run(
            [str(exe), "list"],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    names = []
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if line and not _LIST_JUNK.match(line) and line not in names:
            names.append(line)
    return names


_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW


# ---------------------------------------------------------------------------
# Pairing
# ---------------------------------------------------------------------------
def register(exe: Path, host: str, pin: str, account_id: str | None = None) -> dict:
    """Silent pairing through chiaki-ng, when the installed version offers it.

    chiaki-ng's documented command line has no registration command that we've
    confirmed, so this reports "not supported" and the caller opens the
    engine's own pairing window instead. Keeping it as one function means
    switching to silent pairing later is a one-place change.
    """
    return {"ok": False, "supported": False}


def registration_window_command(exe: Path, host: str) -> list[str]:
    """Command that opens chiaki-ng ready for pairing."""
    return [str(exe)]


# ---------------------------------------------------------------------------
# Settings store
# ---------------------------------------------------------------------------
class SettingsStore(Protocol):
    def read(self, key: str): ...
    def write(self, key: str, value) -> None: ...
    def describe(self) -> str: ...
    def dump(self) -> dict: ...


def to_chiaki_values(s: StreamSettings) -> dict[str, object]:
    s = s.normalised()
    return {
        "resolution": str(s.resolution),  # "720" / "1080"
        "fps": str(s.fps),  # "30" / "60"
        "bitrate": s.bitrate_mbps * 1000,  # chiaki stores kbps; 0 = automatic
        "codec": s.codec,  # "h264" / "h265" / "h265_hdr"
        "hw_decoder": s.hw_decoder,  # "d3d11va" / "auto" / "none"
    }


def apply_stream_settings(store: SettingsStore, s: StreamSettings, backup_path: Path | None = None) -> dict:
    """Write PSRelay's stream settings into chiaki-ng's store. Returns the old values."""
    previous = {}
    for logical, value in to_chiaki_values(s).items():
        for key in SETTING_KEYS[logical]:
            full = f"{SETTINGS_GROUP}/{key}"
            previous[full] = store.read(full)
            store.write(full, value)
    if backup_path is not None and not backup_path.exists():
        # Only the first backup is kept: it is the user's original chiaki-ng setup.
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(json.dumps(previous, indent=2), encoding="utf-8")
    return previous


class IniStore:
    """QSettings IniFormat file, e.g. %APPDATA%\\Chiaki\\Chiaki.ini."""

    def __init__(self, path: Path):
        self.path = path

    def _load(self) -> RawConfigParser:
        cp = RawConfigParser(strict=False, interpolation=None)
        cp.optionxform = str  # Qt keys are case-sensitive
        if self.path.exists():
            cp.read(self.path, encoding="utf-8")
        return cp

    def read(self, key: str):
        group, name = key.split("/", 1)
        cp = self._load()
        return cp.get(group, name, fallback=None)

    def write(self, key: str, value) -> None:
        group, name = key.split("/", 1)
        cp = self._load()
        if not cp.has_section(group):
            cp.add_section(group)
        cp.set(group, name, str(value))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            cp.write(f, space_around_delimiters=False)

    def describe(self) -> str:
        return f"ini file {self.path}"

    def dump(self) -> dict:
        cp = self._load()
        return {f"{s}/{k}": v for s in cp.sections() for k, v in cp.items(s)}


class RegistryStore:
    """QSettings NativeFormat on Windows: HKCU\\Software\\Chiaki\\Chiaki."""

    ROOT = r"Software\Chiaki\Chiaki"

    def __init__(self):
        import winreg  # noqa: F401  (Windows only)

    def _key(self, group: str, write: bool):
        import winreg

        path = self.ROOT + "\\" + group
        if write:
            return winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE | winreg.KEY_READ)
        return winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ)

    def read(self, key: str):
        import winreg

        group, name = key.split("/", 1)
        try:
            with self._key(group, False) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None

    def write(self, key: str, value) -> None:
        import winreg

        group, name = key.split("/", 1)
        with self._key(group, True) as k:
            if isinstance(value, int) and not isinstance(value, bool):
                winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)
            else:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, str(value))

    def describe(self) -> str:
        return "registry HKCU\\" + self.ROOT

    def dump(self) -> dict:
        import winreg

        out = {}
        try:
            with self._key(SETTINGS_GROUP, False) as k:
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    out[f"{SETTINGS_GROUP}/{name}"] = val
                    i += 1
        except OSError:
            pass
        return out


class MemoryStore:
    """For tests and dry runs."""

    def __init__(self, initial: dict | None = None):
        self.data = dict(initial or {})

    def read(self, key):
        return self.data.get(key)

    def write(self, key, value):
        self.data[key] = value

    def describe(self):
        return "in-memory store"

    def dump(self):
        return dict(self.data)


def detect_store(exe: Path | None) -> SettingsStore:
    """Pick the store chiaki-ng is actually using on this machine.

    Order: a portable ini next to the exe, then %APPDATA%\\Chiaki\\Chiaki.ini,
    then the registry. If none exist yet (chiaki-ng never run), use the registry
    on Windows, since that is Qt's default there.
    """
    candidates = []
    if exe is not None:
        candidates += [exe.parent / "Chiaki.ini", exe.parent / "chiaki.ini", exe.parent / "settings" / "Chiaki.ini"]
    if sys.platform == "win32":
        appdata = Path(os.environ.get("APPDATA", ""))
        candidates += [appdata / "Chiaki" / "Chiaki.ini", appdata / "chiaki-ng" / "Chiaki.ini"]
    else:
        candidates += [Path.home() / ".config" / "Chiaki" / "Chiaki.conf"]
    for c in candidates:
        if c.is_file():
            return IniStore(c)
    if sys.platform == "win32":
        return RegistryStore()
    return IniStore(candidates[-1])


def backup_path() -> Path:
    return app_dir() / "chiaki-settings-backup.json"
