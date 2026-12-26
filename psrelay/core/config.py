"""PSRelay's own settings, stored as JSON in %APPDATA%\\PSRelay\\config.json.

Loading is tolerant: unknown keys are ignored and out-of-range values are
clamped, so a hand-edited or older config never stops the app from starting.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .controls import ControlsSettings
from .desktop import clean_place
from .validation import clamp, parse_host, parse_mtu

# v2.25: the PS5 takes far more than 50 Mbps at 1080p. It reports a target of
# about 97% of what it is asked for (asked 40: 38.8 in every stream log; other
# people's tests saw 63.1 at 65 and 97.1 at 100, with a cleaner picture). Its
# encoder spends up to that target in busy scenes, so the old 50 cap also
# capped the picture. Above 50 the steps are wider: 60, 70, 80, 100.
BITRATE_STEPS = (15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 100)
BITRATE_MIN, BITRATE_MAX = BITRATE_STEPS[0], BITRATE_STEPS[-1]


def snap_bitrate(value, default: int = 40) -> int:
    """The nearest Bitrate step (the lower one on a tie), so the menus can show it."""
    try:
        b = float(value)  # 47.9 is nearest 50: rounding to whole Mbps first would make it 45
    except (TypeError, ValueError):
        b = default
    b = max(BITRATE_MIN, min(BITRATE_MAX, b))
    return min(BITRATE_STEPS, key=lambda x: (abs(x - b), x))
RESOLUTIONS = (720, 1080)  # what the PS5 is asked for: a PS5 streams at most 1080p (Sony's limit)
# v1.91: a 1440p/4K request (older "Ask the PS5 for") becomes 1080p + Upscale to
# 2K/4K, which is what any PS5 Remote Play 2K/4K is. The PS5 refuses more than 1080p at
# home and through PSN ("Nagare did not init! AvCap failed to initialize video:
# [InitResult:-6]", 9 Dec), so asking only cost a failed connect.
ASK_TO_UPSCALE = {1440: "1440", 2160: "1440"}  # 4K upscaling was removed in v1.91 (user's choice): 2K
FPS_OPTIONS = (30, 60)
CODECS = ("h264", "h265", "h265_hdr")
# chiaki-ng's Windows decoders (gui/src/qmlsettings.cpp). "auto" lets it pick
# the zero-copy Vulkan path into its Vulkan renderer when the GPU supports it.
STREAM_WINDOWS = ("app", "fullscreen")
ENGINES = ("chiaki", "psrelay")
ACCENTS = ("blue", "teal", "violet", "rose", "bronze", "silver")
APP_ICONS = ("blueprint", "midnight", "paper", "teal", "violet", "rose", "bronze", "silver")  # icon finishes; the first three are shown as Night, Black and Paper since v2.36
# v2.40: how the menus look, never the stream. The first of each is the default.
LOOKS = {"text_size": ("normal", "large", "largest"), "glow": ("soft", "off", "bright"), "density": ("normal", "compact", "roomy"),
         "settings_view": ("full", "simple"), "hints": ("outlined", "filled", "names"),
         "language": ("en", "fr", "de", "ar")}
# v2.40: what the performance overlay can show, where and how big; the round
# controls the player can choose from (engine/cc_layout.h, cc_choices); and
# Quality's presets for the Control Center, as in the page's presetValues.
OVERLAY_NUMBERS = ("fps", "delay", "bitrate", "lost", "battery", "clock")
OVERLAY_PLACES = ("usual", "tl", "tr", "bl", "br")
OVERLAY_SIZES = ("normal", "small", "large")
CC_BUTTONS = ("quality", "overlay", "mark", "timer", "mic", "fullscreen", "wifi", "recovery", "output")
QUALITIES = {"balanced": (25, "sharp"), "high": (40, "fsr"), "best": (80, "fsr")}
BACKGROUNDS = ("animated", "glow", "tide", "shapes", "ripples", "signal", "chip", "joystick", "coil", "city", "black")  # animated = Waves, the original
# Retired colours (v2.13, v2.34) move to the nearest one left; a retired
# background was a still one, so it moves to Black, which is still too.
RETIRED_ACCENTS = {"green": "teal", "orange": "bronze", "red": "rose", "purple": "violet", "pink": "rose"}
DIM_HOURS = (0, 20, 21, 22, 23)  # Dim at night starts at one of these, 0 = off
DECODERS = ("auto", "vulkan", "d3d11va", "cuda", "none")
CONFIG_VERSION = 6  # 6: v2.51 the menu's hold 600 -> 450 ms; 5: v1.84 bitrate 30 -> 40, learned rates relearned, Stretch -> Fit (1:1 on 16:10)
# 4: Upscaling "Sharp" became "FSR 1.0" (v1.69 default, sharper at 1:1)
# 3: 1440p/4K became "Upscale to" (the PS5 is asked for 1080p)


def app_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "PSRelay"


OVERLAY_MODES = ("off", "top", "side")
RECOVERY_MODES = ("off", "smart", "strong")
LEVELS = ("weak", "medium", "strong")  # v2.40: vibration and triggers
LIGHT_BARS = ("", "ffffff", "00a8b0", "7a5cff", "e0409a", "ff8a1f", "30c060")
STICK_RESTS = (0, 5, 10, 15, 20)
SOUNDS = ("normal", "night", "voices")
FRAME_GEN_MODES = ("off", "linear")  # v1.94 (Windows): linear blending; no optical flow ("Flow") yet


UPSCALE_MODES = ("off", "sharp", "enhanced", "fsr")
UPSCALE_TO = ("screen", "1440")  # the 1080p stream drawn at the screen's size or 2K (4K removed in v1.91: a saved 4K becomes 2K)
FSR_SHARPNESS = (0.0, 0.2, 0.5, 1.0, 1.5, 2.0)  # stops, strongest first


@dataclass
class StreamSettings:
    bitrate_mbps: int = 40  # with bitrate_auto: the most PSRelay asks for (v1.84: 40, was 30)
    bitrate_auto: bool = True  # v1.69: learn the highest rate that holds (core/autobitrate.py)
    resolution: int = 1080
    fps: int = 60
    codec: str = "h265"
    hw_decoder: str = "auto"
    mtu: int | None = None  # None = don't touch the network adapter
    window: str = "app"  # "app": the stream shows inside PSRelay; "fullscreen": its own full-screen window
    engine: str = "psrelay"  # always PSRelay's engine now; chiaki-ng only pairs consoles (kept for old configs)
    # PSRelay's engine only:
    pacing: str = "adaptive"  # "adaptive" (steady rhythm when the network is jittery) or "low_latency"
    upscale: str = "fsr"  # v1.69 default: RCAS sharpens even at 1:1 (the crisper look). "off" (bilinear), "sharp" (EWA Lanczos sharp), "enhanced" (+ debanding), "fsr" (sharp + FSR 1.0 RCAS)
    fsr_sharpness: float = 0.2  # FSR 1.0 RCAS in AMD's stops: 0 strongest ... 2 light (AMD's default 0.2)
    fsr_denoise: bool = True  # FSR's noise filter (off: sharper, compression noise sharpened too)
    detail: str = "off"  # Detail boost (v2.55, Windows): "off", "light" or "strong", lifts soft texture in the FSR pass
    upscale_to: str = "screen"  # "screen" or "1440": build the picture at 2K (FSR)
    fit: str = "fit"  # picture fit: "fit" (keep 16:9, bars if needed) or "stretch" (fill the screen)
    color: str = "accurate"  # "accurate" (as the PS5 sends it) or "vivid" (a bit more saturation and contrast)
    hdr: str = "auto"  # HEVC HDR on a screen with Windows HDR on: "auto" sends HDR10 to it, "off" tone maps to SDR
    # v2.20: HEVC HDR on a screen without Windows HDR: "sdr" asks the PS5 for SDR
    # (v1.86, the brightest look), "10bit" still asks for HDR (10-bit) and tone
    # maps it here: more detail in dark scenes (18 Dec side-by-side), a little less punch.
    hdr_sdr: str = "sdr"
    hide_broken: bool = True  # keep the last good picture after a frame FEC couldn't repair
    overlay: str = "off"  # performance strip: "off", "top" (one line) or "side" (stacked, left)
    overlay_show: int = 0  # v2.40: the numbers ticked for it, bits in OVERLAY_NUMBERS' order (0: the usual ones)
    overlay_place: str = "usual"  # OVERLAY_PLACES
    overlay_size: str = "normal"  # OVERLAY_SIZES
    cc_buttons: str = ""  # v2.40: the Control Center's five free round controls, CC_BUTTONS names ("": the first five)
    recovery: str = "smart"  # smart frame recovery: "off", "smart" or "strong" (see engine)
    present: str = "smooth"  # latency: "smooth" (no tearing) or "immediate" (may tear, a little sooner)
    boost: bool = True  # latency: Windows' game scheduling for the engine's threads
    frame_gen: str = "off"  # v1.94: "linear" shows a blend between the PS5's frames (30 fps moves like 60), half a frame later
    wifi_mode: bool = True  # Wi-Fi performance mode while streaming (core/wifi.py)
    latency_test: bool = False  # v1.71: press marker, button-to-picture timing and a per-frame CSV (docs/latency-test.md)
    dualsense: bool = True  # haptics, adaptive triggers and light bar when a DualSense is connected
    motion: bool = True  # the controller's gyro and accelerometer go to the PS5
    vibration: str = "strong"  # v2.40: LEVELS, never more than the PS5's own setting
    triggers: str = "strong"
    light_bar: str = ""  # LIGHT_BARS: the DualSense's light while the game sets none; "" = the PS5's
    stick_rest: int = 0  # percent of a stick's way that counts as resting (STICK_RESTS)
    sound: str = "normal"  # SOUNDS: what gets louder
    mic: bool = True  # microphone to the PS5: the DualSense's mic button or the Control Center unmutes it
    mic_start: bool = False  # start each stream with the mic on (else muted, like a PS5)
    mic_device: str = ""  # part of an input device's name; "" = a DualSense's mic, else Windows' default
    volume: int = 100  # stream sound on this PC, 0..100 (Control Center)
    # Experiments, not in Settings (edited in config.json for A/B tests): what
    # the PS5 is told at the start, which may set how high it lets the rate go.
    exp_launch_rtt_ms: int = 0  # RTT in the launch spec (0: the measured one)
    exp_start_bitrate: bool = False  # send the bitrate in RP-StartBitrate (libchiaki sends zeros)
    # v1.71: when the PS5 keeps its bitrate low on a clean network, try Takion's
    # DEBUG/BITRATE message (unknown effect; the engine logs what the target did)
    exp_bitrate_nudge: bool = False

    def normalised(self) -> "StreamSettings":
        s = StreamSettings()
        s.bitrate_mbps = snap_bitrate(self.bitrate_mbps)
        s.bitrate_auto = self.bitrate_auto is not False
        s.resolution = self.resolution if self.resolution in RESOLUTIONS else 1080
        s.fps = self.fps if self.fps in FPS_OPTIONS else 60
        s.codec = self.codec if self.codec in CODECS else "h265"
        # PSRelay's engine: Vulkan Video (hardware) or software; chiaki-ng's
        # other decoder choices from older configs mean hardware.
        s.hw_decoder = "none" if self.hw_decoder == "none" else "auto"
        s.mtu, _ = parse_mtu(self.mtu)
        s.window = self.window if self.window in STREAM_WINDOWS else "app"
        s.engine = "psrelay"
        s.pacing = self.pacing if self.pacing in ("adaptive", "low_latency") else "adaptive"
        s.upscale = self.upscale if self.upscale in UPSCALE_MODES else "fsr"
        try:
            v = float(self.fsr_sharpness)
        except (TypeError, ValueError):
            v = 0.2
        s.fsr_sharpness = min(FSR_SHARPNESS, key=lambda x: abs(x - v))
        s.fsr_denoise = bool(self.fsr_denoise)
        s.detail = self.detail if self.detail in ("off", "light", "strong") else "off"
        s.fit = self.fit if self.fit in ("fit", "stretch") else "fit"
        up = "1440" if str(self.upscale_to) == "2160" else str(self.upscale_to)  # v1.91: 4K became 2K
        s.upscale_to = up if up in UPSCALE_TO else "screen"
        if self.resolution in ASK_TO_UPSCALE and s.upscale_to == "screen":
            s.upscale_to = ASK_TO_UPSCALE[self.resolution]  # 1440p/4K asked: 1080p upscaled
        s.color = self.color if self.color in ("accurate", "vivid") else "accurate"
        s.hdr = self.hdr if self.hdr in ("auto", "off") else "auto"
        s.hdr_sdr = self.hdr_sdr if self.hdr_sdr in ("sdr", "10bit") else "sdr"
        s.hide_broken = bool(self.hide_broken)
        s.overlay = self.overlay if self.overlay in OVERLAY_MODES else "off"
        s.overlay_show = clamp(self.overlay_show, 0, 2 ** len(OVERLAY_NUMBERS) - 1, 0)
        s.overlay_place = self.overlay_place if self.overlay_place in OVERLAY_PLACES else "usual"
        s.overlay_size = self.overlay_size if self.overlay_size in OVERLAY_SIZES else "normal"
        s.cc_buttons = ",".join(dict.fromkeys(b for b in str(self.cc_buttons or "").split(",") if b in CC_BUTTONS))
        s.recovery = self.recovery if self.recovery in RECOVERY_MODES else "smart"
        s.hide_broken = s.recovery != "off"  # older name for the same thing
        s.present = self.present if self.present in ("smooth", "immediate") else "smooth"
        s.boost = bool(self.boost)
        s.frame_gen = self.frame_gen if self.frame_gen in FRAME_GEN_MODES else "off"
        s.wifi_mode = bool(self.wifi_mode)
        s.latency_test = self.latency_test is True
        s.dualsense = self.dualsense is not False
        s.motion = self.motion is not False
        s.vibration = self.vibration if self.vibration in LEVELS else "strong"
        s.triggers = self.triggers if self.triggers in LEVELS else "strong"
        s.light_bar = self.light_bar if self.light_bar in LIGHT_BARS else ""
        s.stick_rest = self.stick_rest if self.stick_rest in STICK_RESTS else 0
        s.sound = self.sound if self.sound in SOUNDS else "normal"
        s.mic = self.mic is not False
        s.mic_start = self.mic_start is True
        s.mic_device = " ".join(self.mic_device.split())[:120] if isinstance(self.mic_device, str) else ""
        try:
            s.volume = max(0, min(100, int(self.volume)))
        except (TypeError, ValueError):
            s.volume = 100
        try:
            v = int(self.exp_launch_rtt_ms)
            s.exp_launch_rtt_ms = v if 0 <= v <= 500 else 0
        except (TypeError, ValueError):
            s.exp_launch_rtt_ms = 0
        s.exp_start_bitrate = self.exp_start_bitrate is True
        s.exp_bitrate_nudge = self.exp_bitrate_nudge is True
        return s


@dataclass
class WatchdogSettings:
    handshake_timeout_s: float = 25.0  # time allowed before the first video arrives
    stall_timeout_s: float = 4.0  # no inbound data for this long = stall
    stall_min_kbps: int = 300  # below this inbound rate counts as "no data"
    hang_timeout_s: float = 5.0  # window "Not responding" for this long = hang
    max_recoveries: int = 3  # within recovery_window_s, then give up
    recovery_window_s: float = 120.0

    def normalised(self) -> "WatchdogSettings":
        d = WatchdogSettings()
        return WatchdogSettings(
            handshake_timeout_s=clamp(self.handshake_timeout_s, 5.0, 120.0, d.handshake_timeout_s),
            stall_timeout_s=clamp(self.stall_timeout_s, 1.5, 30.0, d.stall_timeout_s),
            stall_min_kbps=clamp(self.stall_min_kbps, 0, 5000, d.stall_min_kbps),
            hang_timeout_s=clamp(self.hang_timeout_s, 2.0, 60.0, d.hang_timeout_s),
            max_recoveries=clamp(self.max_recoveries, 0, 10, d.max_recoveries),
            recovery_window_s=clamp(self.recovery_window_s, 10.0, 3600.0, d.recovery_window_s),
        )


CONSOLE_MODELS = ("", "digital", "slim", "slim-digital", "pro")
CONSOLE_ROUTES = ("auto", "home", "psn")


@dataclass
class Console:
    name: str
    host: str
    nickname: str  # the console's name as registered in chiaki-ng ("chiaki list")
    duid: str = ""  # PSN device ID: set for consoles added from the PSN account
    # v1.46-v1.90 remembered here a resolution the PS5 refused (through PSN /
    # at home). Unused since v1.91: the PS5 is never asked for more than 1080p
    # (StreamSettings.normalised). Kept so older configs load and save as before.
    refused_res_psn: int = 0
    refused_res_home: int = 0
    # How to reach it: "auto" (home network if it answers there, else PSN),
    # "home" (home network only) or "psn" (always through PSN: the home
    # network isn't searched first, which saves time away from home).
    route: str = "auto"
    model: str = ""  # v2.40: which PS5 it is, for its drawing (CONSOLE_MODELS), "" = the first PS5
    # Auto bitrate (v1.69): the rate learned to hold on each route, 0 = not yet.
    auto_home_mbps: int = 0
    auto_away_mbps: int = 0

    @property
    def psn_only(self) -> bool:
        """Added through PSN, never paired on a local network: no LAN address."""
        return bool(self.duid) and not self.host

    @classmethod
    def from_dict(cls, d: dict) -> "Console | None":
        nickname = str(d.get("nickname", "")).strip()
        duid = str(d.get("duid", "") or "").strip()
        raw_host = str(d.get("host", "") or "").strip()
        if duid and not raw_host:
            host, err = "", None
        else:
            host, err = parse_host(raw_host)
        if err or not nickname:
            return None
        name = str(d.get("name", "")).strip() or nickname
        def res(key):
            try:
                v = int(d.get(key, 0) or 0)
            except (TypeError, ValueError):
                return 0
            return v if v in (1440, 2160) else 0

        route = str(d.get("route", "auto") or "auto")
        if route not in CONSOLE_ROUTES or (route == "home" and not host):
            route = "auto"  # "home" needs a console paired on the home network
        def learned(key):
            try:
                v = int(d.get(key, 0) or 0)
            except (TypeError, ValueError):
                return 0
            return v if BITRATE_MIN <= v <= BITRATE_MAX else 0

        return cls(name=name[:40], host=host, nickname=nickname, duid=duid,
                   refused_res_psn=res("refused_res_psn"), refused_res_home=res("refused_res_home"), route=route,
                   model=d.get("model") if d.get("model") in CONSOLE_MODELS else "",
                   auto_home_mbps=learned("auto_home_mbps"), auto_away_mbps=learned("auto_away_mbps"))


MIX_KEYS = ("resolution", "bitrate_mbps", "bitrate_auto", "upscale", "upscale_to")
LAG_KEYS = ("present", "pacing", "recovery", "frame_gen")  # v1.95: what a Latency mode sets


def clean_mix(raw, keys=MIX_KEYS) -> dict:
    """v1.92: a saved Custom Quality mix (v1.95: or Latency mix, keys=LAG_KEYS),
    only its known keys with plain values (StreamSettings.normalised checks
    the values when it's applied)."""
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if k in keys and isinstance(v, (int, str, bool)) and not isinstance(v, float)}


@dataclass
class AppConfig:
    chiaki_path: str = ""  # empty = auto-detect
    ps_long_press_ms: int = 450  # of 165 logged presses of Options none lasted 322 to 630 ms
    raise_stream_priority: bool = True
    fullscreen: bool = False  # PSRelay's own window (the stream is always full screen)
    window_place: list = field(default_factory=list)  # v2.41: its last size and place (core/desktop.py)
    accent: str = "blue"  # Appearance colour (ui/web/themes.js)
    background: str = "animated"  # Appearance background (v2.34: Waves by default again)
    app_icon: str = "blueprint"  # Appearance > App icon (v2.5): blueprint (Night), midnight (Black) or paper
    menu_sounds: bool = False  # soft clicks on menu moves (never while streaming)
    on_start: str = "home"  # "home", or "connect": wake and connect to the last console on start (5 s to cancel)
    config_version: int = CONFIG_VERSION
    stream: StreamSettings = field(default_factory=StreamSettings)
    watchdog: WatchdogSettings = field(default_factory=WatchdogSettings)
    controls: ControlsSettings = field(default_factory=ControlsSettings)
    consoles: list[Console] = field(default_factory=list)
    last_console: int = 0
    seen_version: str = ""  # the version that ran last: a newer one lights up its number once
    cc_hints_shown: int = 0  # streams that showed the "hold Options for the Control Center" hint
    quick_fails: int = 0  # v2.41: reconnects without the connection test that brought no picture (core/runner.py)
    # Looking for consoles on the local network (discovery messages to the
    # devices on it) only with the user's permission: "ask" until they choose,
    # then "yes" or "no" (Your PS5s on home can change it).
    lan_search: str = "ask"
    # v1.87: every stream's anonymised logs are uploaded (core/logupload.py)
    # only when this is True. v1.92 (field guide: dark patterns, the user's
    # choice of 9 Dec): a real choice. The first page needs an answer
    # (logs_answered), either one; Settings > System changes it later.
    logs_consent: bool = False
    logs_answered: bool = False
    # v1.92: Settings > Appearance > Reduce motion (else the system's setting).
    reduce_motion: bool | None = None  # None: never started yet, so the page takes the system's choice
    text_size: str = "normal"  # v2.40, these six: LOOKS
    language: str = "en"  # the menus' words, words.js
    glow: str = "soft"
    density: str = "normal"
    settings_view: str = "full"  # simple: only the ten settings that matter most
    hints: str = "outlined"  # how the button prompts look
    high_contrast: bool = False
    dim_from: int = 0  # v2.40: Dim at night: the hour the menus get darker and warmer (until 7), 0 = off
    # v1.92: the player's own Quality mix, kept when they try a preset, so
    # Custom can bring it back (keys: resolution, bitrate_mbps, bitrate_auto,
    # upscale, upscale_to; checked by StreamSettings when applied).
    custom_mix: dict = field(default_factory=dict)
    custom_lag: dict = field(default_factory=dict)  # v1.95: the player's own Latency mix, kept while they try a mode

    # ---- persistence -------------------------------------------------------
    # Set when config.json couldn't be read in full: a copy was kept and the
    # app says so once (never silently start over and overwrite the consoles).
    load_problem: str = field(default="", repr=False, compare=False)

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        path = path or app_dir() / "config.json"
        try:
            for tries_left in range(4, -1, -1):
                try:
                    blob = path.read_bytes()
                    break
                except FileNotFoundError:
                    return cls()  # first run
                except OSError:  # a backup or antivirus holds it for a moment
                    if not tries_left:
                        raise
                    time.sleep(READ_RETRY_S)
        except OSError as e:
            cfg = cls()
            cfg._unread = True  # the file may be fine: save() keeps a copy before replacing it
            cfg.load_problem = (f"PSRelay couldn't read its settings file ({e.strerror or e}). "
                                "Close and reopen PSRelay to try again. If you change a setting first, "
                                "your old settings are kept as a config.bad file next to it.")
            return cfg
        try:
            raw = json.loads(blob.decode("utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("not a settings object")
            cfg = cls._from_raw(raw)
        except Exception as e:  # damaged or hand-edited file: keep it, start with defaults
            cfg = cls()
            kept = _keep_bad_copy(path)
            cfg.load_problem = ("PSRelay's settings file was damaged, so it started with default settings. "
                                f"The old file was kept as {kept.name if kept else 'config.json'}.")
            try:
                from .applog import log

                log.warning("config.json couldn't be read (%s): kept as %s", e, kept)
            except Exception:
                pass
            return cfg
        dropped = [d for d in raw.get("consoles") or [] if isinstance(d, dict)] if isinstance(raw.get("consoles"), list) else []
        if len(dropped) > len(cfg.consoles):
            kept = _keep_bad_copy(path)
            cfg.load_problem = (f"{len(dropped) - len(cfg.consoles)} saved console(s) had an address PSRelay can't use any more "
                                f"and aren't shown. The old settings were kept as {kept.name if kept else 'config.json'}.")
        # v1.93: the file as read, so the next save logs what changed (a
        # migration included: it shows up in that save, source "migration").
        cfg._saved_flat = _flat_settings(raw)
        if _flat_settings(cfg._data()) != cfg._saved_flat:
            cfg._pending_source = "migration on load"
        return cfg

    @classmethod
    def _from_raw(cls, raw: dict) -> "AppConfig":
        cfg = cls()
        cfg.chiaki_path = str(raw.get("chiaki_path", ""))
        cfg.ps_long_press_ms = clamp(raw.get("ps_long_press_ms", 450), 300, 2000, 450)
        cfg.raise_stream_priority = bool(raw.get("raise_stream_priority", True))
        cfg.fullscreen = bool(raw.get("fullscreen", False))
        acc = RETIRED_ACCENTS.get(raw.get("accent"), raw.get("accent"))
        cfg.accent = acc if acc in ACCENTS else "blue"
        bg = raw.get("background") or "animated"
        cfg.background = bg if bg in BACKGROUNDS else "black"
        cfg.app_icon = raw.get("app_icon") if raw.get("app_icon") in APP_ICONS else "blueprint"
        cfg.menu_sounds = raw.get("menu_sounds") is True
        cfg.window_place = clean_place(raw.get("window_place"))
        cfg.dim_from = raw.get("dim_from") if raw.get("dim_from") in DIM_HOURS else 0
        for k, vals in LOOKS.items():
            setattr(cfg, k, raw.get(k) if raw.get(k) in vals else vals[0])
        cfg.high_contrast = raw.get("high_contrast") is True
        cfg.on_start = "connect" if raw.get("on_start") == "connect" else "home"
        st = raw.get("stream") if isinstance(raw.get("stream"), dict) else {}
        if "recovery" not in st and st.get("hide_broken") is False:
            st = {**st, "recovery": "off"}  # "Hide broken frames: Off" from before v1.22
        cfg.stream = _load_dc(StreamSettings, st).normalised()
        try:
            version = int(raw.get("config_version", 1) or 1)
        except (TypeError, ValueError):
            version = 1
        if version < 2 and cfg.stream.hw_decoder == "d3d11va":
            cfg.stream.hw_decoder = "auto"  # v1 default, not a user choice
        if version < 3 and cfg.stream.resolution > 1080:
            # Before v1.47, 1440p and 4K asked the PS5 for that resolution, which
            # it refuses through PSN (a failed connect every time). What was
            # meant is a 2K/4K picture: 1080p from the PS5, upscaled on this PC.
            if cfg.stream.upscale_to == "screen":
                cfg.stream.upscale_to = str(cfg.stream.resolution)
            cfg.stream.resolution = 1080
        if version < 4 and cfg.stream.upscale == "sharp":
            # Sharp (Lanczos) does no sharpening when the picture isn't scaled
            # (1080p on a 1080p screen); FSR's RCAS does, which is most of the
            # crispness people see in other apps. Switched once; "Sharp" can still
            # be picked again in Settings.
            cfg.stream.upscale = "fsr"
        if version < 6 and cfg.ps_long_press_ms == 600:
            cfg.ps_long_press_ms = 450  # the old default; there is no setting for it
        migrate_v5 = version < 5
        if migrate_v5:
            # v1.84 (7 Dec stream next to another app on the same line): the old
            # default of 30 Mbps, and an auto rate learned down to 20 under
            # v1.69-v1.83's rules (lasting damage stepped it down, though the
            # damage was the line's loss at any rate), kept the PS5 at 15-16
            # Mbps while another app ran 39-40. 30 was the default, not a choice.
            if cfg.stream.bitrate_mbps == 30:
                cfg.stream.bitrate_mbps = 40
            # Stretch enlarged 1080p 1.11x on a 16:10 laptop: softer, and
            # 8 -> 18 ms to present. Fit shows it 1:1 with thin bars. Switched
            # once; Stretch can still be picked again in Settings.
            if cfg.stream.fit == "stretch":
                cfg.stream.fit = "fit"
        cfg.watchdog = _load_dc(WatchdogSettings, raw.get("watchdog")).normalised()
        cfg.controls = _load_dc(ControlsSettings, raw.get("controls")).normalised()
        consoles = raw.get("consoles")
        cfg.consoles = [c for c in (Console.from_dict(d) for d in (consoles if isinstance(consoles, list) else []) if isinstance(d, dict)) if c]
        if migrate_v5:
            for c in cfg.consoles:
                c.auto_home_mbps = c.auto_away_mbps = 0  # relearned from the setting (v1.84 rules)
        cfg.last_console = clamp(raw.get("last_console", 0), 0, max(0, len(cfg.consoles) - 1), 0)
        cfg.cc_hints_shown = clamp(raw.get("cc_hints_shown", 0), 0, 99, 0)
        cfg.quick_fails = clamp(raw.get("quick_fails", 0), 0, 9, 0)
        cfg.seen_version = str(raw.get("seen_version") or "")[:20]
        cfg.lan_search = raw.get("lan_search") if raw.get("lan_search") in ("ask", "yes", "no") else "ask"
        cfg.logs_consent = raw.get("logs_consent") is True
        cfg.logs_answered = raw.get("logs_answered") is True or cfg.logs_consent
        cfg.reduce_motion = raw["reduce_motion"] if isinstance(raw.get("reduce_motion"), bool) else None
        cfg.custom_mix = clean_mix(raw.get("custom_mix"))
        cfg.custom_lag = clean_mix(raw.get("custom_lag"), LAG_KEYS)
        return cfg

    def refresh_experiments(self, path: Path | None = None) -> None:
        """The experiment keys (exp_*) are only ever edited in config.json, never
        in Settings, so the file wins: re-read them before saving and at stream
        start. Before v1.54 the app wrote its in-memory copy back when a stream
        started, undoing an edit made while it was open (3 Dec: rtt 2 -> 0)."""
        path = path or app_dir() / "config.json"
        try:
            st = json.loads(path.read_text(encoding="utf-8")).get("stream")
        except (OSError, ValueError, AttributeError):
            return
        if not isinstance(st, dict):
            return
        probe = StreamSettings()  # a key not in the file: its default (the experiment ended)
        for k in EXPERIMENT_KEYS:
            if k in st:
                setattr(probe, k, st[k])
        probe = probe.normalised()
        for k in EXPERIMENT_KEYS:
            setattr(self.stream, k, getattr(probe, k))

    def _data(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "load_problem"}

    def save(self, path: Path | None = None, source: str = "") -> None:
        """source (v1.93): what changed the settings, for the log line listing
        the changes; by default the function that called save()."""
        path = path or app_dir() / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        # Atomic write: a crash mid-save must never leave a half-written config.
        # One save at a time (UI threads and the Control Center can both save),
        # settings read inside it, so an older copy is never written last.
        with _SAVE_LOCK:
            if getattr(self, "_unread", False):
                if path.exists() and not _keep_bad_copy(path):
                    logging.getLogger("psrelay").warning("config.json still can't be read: not replaced")
                    return
                self._unread = False
            self.refresh_experiments(path)
            data = self._data()
            _log_changes(self, data, source)
            text = json.dumps(data, indent=2)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".json")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(text)
                os.replace(tmp, path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise


EXPERIMENT_KEYS = ("exp_launch_rtt_ms", "exp_start_bitrate", "exp_bitrate_nudge")

# v1.93: settings changes in PSRelay's log, with what changed them (9 Dec: the
# picture fit was back to Stretch and nothing said whether a migration, a
# Settings page or the Control Center did it). Values of keys that could name
# a person, a place or a secret are never written, only that they changed.
_PRIVATE_KEY = re.compile(r"(?i)(host|name|nick|regist|key|token|duid|mac|account|path|device|psn_id|online_id|morning|mix)")
MAX_LOGGED_CHANGES = 30


def _flat_settings(d, prefix: str = "") -> dict:
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flat_settings(v, f"{prefix}{k}."))
    elif isinstance(d, list) and prefix.startswith("consoles"):
        for i, v in enumerate(d):
            out.update(_flat_settings(v, f"{prefix[:-1]}[{i}]."))
    else:
        out[prefix[:-1]] = d
    return out


def _shown(key: str, v) -> str:
    if v is _MISSING:
        return "-"
    if _PRIVATE_KEY.search(key.rsplit(".", 1)[-1]):
        return "(set)" if v not in ("", None, [], {}) else "(empty)"
    s = json.dumps(v) if not isinstance(v, str) else v
    return s if len(s) <= 40 else s[:37] + "..."


_MISSING = object()


def _log_changes(cfg, data: dict, source: str = "") -> None:
    try:
        now = _flat_settings(data)
        before = getattr(cfg, "_saved_flat", None)
        cfg._saved_flat = now
        if before is None:
            return
        changed = sorted(k for k in set(now) | set(before) if now.get(k, _MISSING) != before.get(k, _MISSING))
        if not changed:
            return
        if not source:
            f = sys._getframe(2)  # save()'s caller
            source = f.f_code.co_name if f else "?"
        pending = getattr(cfg, "_pending_source", "")
        if pending:
            source, cfg._pending_source = f"{pending}, then {source}", ""
        items = [f"{k} {_shown(k, before.get(k, _MISSING))} -> {_shown(k, now.get(k, _MISSING))}" for k in changed[:MAX_LOGGED_CHANGES]]
        more = f" (+{len(changed) - MAX_LOGGED_CHANGES} more)" if len(changed) > MAX_LOGGED_CHANGES else ""
        logging.getLogger("psrelay").info("Settings changed (%s): %s%s", source, ", ".join(items), more)
    except Exception:
        pass

_SAVE_LOCK = threading.Lock()
READ_RETRY_S = 0.2


def _keep_bad_copy(path: Path) -> Path | None:
    """Copy a settings file PSRelay couldn't fully read next to it, once per load."""
    dest = path.with_name(f"config.bad-{time.strftime('%Y%m%d-%H%M%S')}.json")
    try:
        shutil.copy2(path, dest)
        return dest
    except OSError:
        return None


def _load_dc(cls, raw):
    obj = cls()
    if isinstance(raw, dict):
        for key in obj.__dataclass_fields__:
            if key in raw:
                setattr(obj, key, raw[key])
    return obj
