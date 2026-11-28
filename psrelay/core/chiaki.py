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

# Exact key names and value formats from chiaki-ng 1.10.1 (gui/src/settings.cpp).
# PSRelay writes both the local and the remote (PSN) PS5 keys.
SETTING_KEYS = {
    "resolution": ("resolution_local_ps5", "resolution_remote_ps5"),  # "720p" / "1080p"
    "fps": ("fps_local_ps5", "fps_remote_ps5"),  # int 30 / 60
    "bitrate": ("bitrate_local_ps5", "bitrate_remote_ps5"),  # uint kbps, 0 = automatic
    "codec": ("codec_local_ps5", "codec_remote_ps5"),  # "h264" / "h265" / "h265_hdr"
    "hw_decoder": ("hw_decoder",),  # "auto" / "vulkan" / "d3d11va" / "cuda" / "none"
    "renderer": ("render_backend",),  # "vulkan" / "opengl" (gui/src/settings.cpp)
    "window_type": ("window_type",),  # "Adjust Manually" / "Fullscreen"
}
# In PSRelay: a normal stream window that PSRelay frames inside its own
# (core/embed.py). chiaki-ng keeps rendering with its own swapchain.
WINDOW_TYPES = {"app": "Adjust Manually", "fullscreen": "Fullscreen"}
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
    """`chiaki [options] stream <nickname> <host>`.

    Options must come BEFORE the command: chiaki-ng's parser uses
    ParseAsPositionalArguments (gui/src/main.cpp), so anything after
    "stream" is a positional argument, and the last one is taken as the host.
    """
    opts = [a for a in cfg.chiaki_extra_args if a]
    if cfg.stream.normalised().window == "app":
        opts = [a for a in opts if a != "--fullscreen"]  # PSRelay frames the stream itself
    if cfg.exit_on_stream_end and "--exit-app-on-stream-exit" not in opts:
        opts.append("--exit-app-on-stream-exit")
    if getattr(cfg, "dualsense_haptics", False) and "--dualsense" not in opts:
        opts.append("--dualsense")
    return [str(exe), *opts, "stream", console.nickname, console.host]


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
    # chiaki-ng prints one "Host: <nickname> " line per registered console.
    names = []
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if line.startswith("Host:"):
            line = line[len("Host:"):].strip()
        elif _LIST_JUNK.match(line):
            continue
        if line and line not in names:
            names.append(line)
    return names


_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW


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
        "resolution": f"{s.resolution}p",  # chiaki-ng reads "720p" / "1080p"
        "fps": int(s.fps),
        "bitrate": s.bitrate_mbps * 1000,  # chiaki stores kbps; 0 = automatic
        "codec": s.codec,  # "h264" / "h265" / "h265_hdr"
        "hw_decoder": s.hw_decoder,
        "renderer": s.renderer,
        "window_type": WINDOW_TYPES[s.window],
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
        if isinstance(value, (bytes, bytearray)):
            value = "@ByteArray(" + bytes(value).decode("latin-1") + ")"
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
            kind, data = qt_reg_encode(value)  # same encoding QSettings uses
            winreg.SetValueEx(k, name, 0, kind, data)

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


# ---------------------------------------------------------------------------
# PSN account -> chiaki-ng
# ---------------------------------------------------------------------------
def write_psn(store: "SettingsStore", account_id: str, auth_token: str = "", refresh_token: str = "", expires_at: float = 0.0) -> None:
    """Hand PSRelay's PSN sign-in to chiaki-ng.

    With settings/psn_account_id set, chiaki-ng's Register dialog fills in the
    account ID and hides its own PSN sign-in. With the tokens as well, its
    "remote connection via PSN" works too. The expiry uses chiaki-ng's
    format ("yyyy-MM-dd HH:mm:ss t"); if it can't parse it, chiaki-ng just
    refreshes the token first, which is harmless.
    """
    import time as _t

    store.write("settings/psn_account_id", account_id)
    if auth_token and refresh_token:
        exp = _t.strftime("%Y-%m-%d %H:%M:%S UTC", _t.gmtime(expires_at or 0))
        store.write("settings/psn_auth_token", auth_token)
        store.write("settings/psn_refresh_token", refresh_token)
        store.write("settings/psn_auth_token_expiry", exp)


def clear_psn(store: "SettingsStore") -> None:
    for k in ("psn_account_id", "psn_auth_token", "psn_refresh_token", "psn_auth_token_expiry"):
        store.write(f"settings/{k}", "")


# ---------------------------------------------------------------------------
# Registered consoles (read-only) and wake-up
# ---------------------------------------------------------------------------
def qt_bytearray(value) -> bytes | None:
    """Decode a QByteArray as QSettings stores it ("@ByteArray(...)").

    In the Windows registry Qt writes the text as UTF-16; it uses REG_BINARY
    when the bytes contain NULs (registration keys do), REG_SZ otherwise.
    """
    if isinstance(value, (bytes, bytearray)):
        try:
            value = bytes(value).decode("utf-16-le")
        except UnicodeDecodeError:
            return None
    if not isinstance(value, str):
        return None
    value = value.rstrip("\x00")
    if value.startswith("@ByteArray(") and value.endswith(")"):
        return value[len("@ByteArray("):-1].encode("latin-1", errors="replace")
    return value.encode("latin-1", errors="replace")


def wake_credential(regist_key: bytes) -> int | None:
    """chiaki-ng's rule: the regist key up to the first NUL, read as hex (<= 8 chars)."""
    key = regist_key.split(b"\x00", 1)[0]
    if not key or len(key) > 8:
        return None
    try:
        return int(key.decode("ascii"), 16)
    except (UnicodeDecodeError, ValueError):
        return None


def registered_hosts(root_path: str = r"Software\Chiaki\Chiaki") -> list[dict]:
    """[{nickname, regist_key(bytes), target(int)}] from chiaki-ng's registry settings (Windows)."""
    if sys.platform != "win32":
        return []
    import winreg

    out = []
    base = root_path + r"\registered_hosts"
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, base)
    except OSError:
        return []
    with root:
        i = 0
        while True:
            try:
                sub = winreg.EnumKey(root, i)
            except OSError:
                break
            i += 1
            try:
                with winreg.OpenKey(root, sub) as k:
                    def val(name):
                        try:
                            return winreg.QueryValueEx(k, name)[0]
                        except OSError:
                            return None
                    nick = val("server_nickname")
                    rk = qt_bytearray(val("rp_regist_key")) or b""
                    tgt = val("target")
                    mac = qt_bytearray(val("server_mac")) or b""
                    if nick:
                        out.append({"nickname": str(nick), "regist_key": rk, "target": int(tgt or 0), "mac": mac,
                                    "rp_key": qt_bytearray(val("rp_key")) or b"",
                                    "psn_only": val("ap_name") == PSN_ENTRY_TAG})
            except OSError:
                continue
    return out


# ---------------------------------------------------------------------------
# Saving a newly paired console (what chiaki-ng's Settings::AddRegisteredHost does)
# ---------------------------------------------------------------------------
REG_SZ, REG_BINARY, REG_DWORD = 1, 3, 4


def qt_reg_encode(value) -> tuple[int, object]:
    """Encode a value the way QSettings writes it to the Windows registry.

    int -> REG_DWORD. str -> REG_SZ. QByteArray -> the string
    "@ByteArray(<latin-1 bytes>)", stored as REG_SZ, or as REG_BINARY UTF-16LE
    when it contains a NUL (QSettings' rule, qsettings_win.cpp).
    """
    if isinstance(value, bool):
        value = int(value)
    if isinstance(value, int):
        return REG_DWORD, value & 0xFFFFFFFF
    if isinstance(value, (bytes, bytearray)):
        text = "@ByteArray(" + bytes(value).decode("latin-1") + ")"
    else:
        text = str(value)
        if text.startswith("@"):
            text = "@" + text  # QSettings escapes a leading @
    if "\x00" in text:
        return REG_BINARY, text.encode("utf-16-le")
    return REG_SZ, text


def host_record(r) -> dict:
    """The fields RegisteredHost::SaveToSettings writes (gui/src/host.cpp)."""
    return {
        "target": int(r.target),
        "ap_ssid": r.ap_ssid,
        "ap_bssid": r.ap_bssid,
        "ap_key": r.ap_key,
        "ap_name": r.ap_name,
        "server_nickname": r.nickname,
        "server_mac": bytes(r.mac),
        "rp_regist_key": bytes(r.regist_key),
        "rp_key_type": int(r.rp_key_type),
        "rp_key": bytes(r.rp_key),
        "console_pin": "",
    }


CHIAKI_REG_ROOT = r"Software\Chiaki\Chiaki"  # QSettings("Chiaki", "Chiaki")

# ---------------------------------------------------------------------------
# Consoles added through PSN, without the local network
#
# chiaki-ng (gui/src/qmlbackend.cpp, updatePsnHosts) lists a console from the
# PSN account as connectable only if a registered host with the same nickname
# exists. The keys in that entry are never used for a PSN connection: a PSN
# session passes empty keys (connectToHost) and registers with the console
# again over the PSN tunnel, using its fresh keys (lib/src/session.c,
# regist_cb). So a console the account owns can be added with an entry that
# carries only its name. It's tagged so a later pairing on the local network
# replaces it.
PSN_ENTRY_TAG = "PSRelay:PSN"


def psn_entry_mac(duid: str) -> bytes:
    """A stable, locally administered MAC for a PSN-only entry (never a real NIC's)."""
    import hashlib

    b = bytearray(hashlib.sha256(duid.encode()).digest()[:6])
    b[0] = (b[0] | 0x02) & 0xFE  # locally administered, unicast
    return bytes(b)


def psn_entry(nickname: str, duid: str):
    from .regist import TARGET_PS5_1, Registered

    return Registered(nickname=nickname, regist_key=bytes(16), rp_key=bytes(16), rp_key_type=0,
                      mac=psn_entry_mac(duid), ap_name=PSN_ENTRY_TAG, target=TARGET_PS5_1)


def add_psn_console(nickname: str, duid: str, root_path: str = CHIAKI_REG_ROOT) -> bool:
    """Make a PSN console connectable in chiaki-ng. False if it's already paired."""
    if any(h["nickname"] == nickname and not h.get("psn_only") for h in registered_hosts(root_path)):
        return False
    save_registered_host(psn_entry(nickname, duid), root_path)
    return True


def save_registered_host(r, root_path: str = CHIAKI_REG_ROOT) -> None:
    """Add (or replace, matched by MAC) a console in chiaki-ng's registered_hosts."""
    if sys.platform != "win32":
        raise OSError("Saving a paired console is only supported on Windows")
    import winreg

    base = root_path + r"\registered_hosts"
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, base, 0, winreg.KEY_READ | winreg.KEY_WRITE) as root:
        try:
            size = int(winreg.QueryValueEx(root, "size")[0])
        except OSError:
            size = 0
        index = size + 1
        for i in range(1, size + 1):
            try:
                with winreg.OpenKey(root, str(i)) as k:
                    def val(name):
                        try:
                            return winreg.QueryValueEx(k, name)[0]
                        except OSError:
                            return None
                    same_mac = qt_bytearray(val("server_mac")) == bytes(r.mac)
                    # Paired on the network after being added through PSN:
                    # the real pairing takes the PSN entry's place.
                    psn_entry = val("ap_name") == PSN_ENTRY_TAG and val("server_nickname") == r.nickname
                    if same_mac or psn_entry:
                        index = i
                        break
            except OSError:
                continue
        with winreg.CreateKeyEx(root, str(index), 0, winreg.KEY_WRITE) as k:
            for name, value in host_record(r).items():
                kind, data = qt_reg_encode(value)
                winreg.SetValueEx(k, name, 0, kind, data)
        if index > size:
            winreg.SetValueEx(root, "size", 0, REG_DWORD, index)


# ---------------------------------------------------------------------------
# Away from home: chiaki-ng's auto-connect (gui/src/qmlbackend.cpp)
# ---------------------------------------------------------------------------
# With settings/auto_connect_mac set to a paired console's MAC, chiaki-ng
# started without a command connects to it by itself: directly if it's on
# the home network, otherwise (after ~5 s) through PSN, using the PSN
# tokens in its settings. settings/window_type "Fullscreen" makes that
# stream full screen.
AWAY_KEYS = ("settings/auto_connect_mac", "settings/window_type")


def build_away_command(exe: Path, cfg: AppConfig) -> list[str]:
    opts = []
    if cfg.exit_on_stream_end:
        opts.append("--exit-app-on-stream-exit")
    if getattr(cfg, "dualsense_haptics", False):
        opts.append("--dualsense")
    return [str(exe), *opts]


def prepare_away(store: "SettingsStore", mac: bytes) -> dict:
    previous = {k: store.read(k) for k in AWAY_KEYS}
    store.write("settings/auto_connect_mac", bytes(mac))
    if store.read("settings/window_type") is None:
        store.write("settings/window_type", "Fullscreen")
    return previous


def restore_away(store: "SettingsStore", previous: dict) -> None:
    """Put auto-connect back, so opening chiaki-ng yourself later doesn't auto-connect."""
    store.write("settings/auto_connect_mac", previous.get("settings/auto_connect_mac") or b"")
    if previous.get("settings/window_type") is not None:
        store.write("settings/window_type", previous["settings/window_type"])


def backup_path() -> Path:
    return app_dir() / "chiaki-settings-backup.json"
