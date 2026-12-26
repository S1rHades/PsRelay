"""PSRelay's own streaming engine (engine/psrelay_engine.c).

libchiaki for the Remote Play protocol, FFmpeg for decoding (Vulkan Video
hardware decode, software as a fallback) and libplacebo for presenting with a
Vulkan swapchain on PSRelay's own window. Stage 1 is video only.

This module finds the engine and prepares its connection details. Those go to
the engine on stdin as key=value lines (never on the command line).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .config import OVERLAY_PLACES, BITRATE_MAX, BITRATE_MIN, Console, StreamSettings
from .validation import clamp

EXE = "psrelay-engine.exe"


def bundled_dir() -> Path | None:
    """The release zip puts the engine in PSRelay/engine/ next to PSRelay.exe."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "engine"
    return None


def find_engine() -> Path | None:
    dirs = [bundled_dir(), Path(__file__).resolve().parents[2] / "dist" / "engine"]
    for d in dirs:
        if d and (d / EXE).is_file():
            return d / EXE
    return None


def owner_window() -> int | None:
    """PSRelay's main window, so the stream window can sit inside it."""
    if sys.platform != "win32":
        return None
    from .embed import _find_window

    try:
        return _find_window(os.getpid(), "PSRelay")
    except Exception:
        return None


def build_command(exe: Path) -> list[str]:
    cmd = [str(exe)]
    owner = owner_window()
    if owner:
        cmd += ["--owner", str(int(owner))]
    return cmd


RESOLUTIONS = {720: (1280, 720), 1080: (1920, 1080), 1440: (2560, 1440), 2160: (3840, 2160)}


def _stream_lines(s: StreamSettings) -> dict:
    # The rate as given, only kept to 15..100: auto bitrate steps between the
    # menus' choices (95 after a drop at 100), and snapping it to a choice
    # would send the rate that just failed (v2.25 ponytail review).
    bitrate = clamp(s.bitrate_mbps, BITRATE_MIN, BITRATE_MAX, 40)
    s = s.normalised()
    w, h = RESOLUTIONS.get(s.resolution, (1920, 1080))
    return {
        "width": w,
        "height": h,
        "fps": s.fps,
        "bitrate_kbps": bitrate * 1000,
        "codec": s.codec,
        # Vulkan Video hardware decode on the engine's own Vulkan device unless
        # software decode was chosen; the engine falls back by itself if needed.
        "decoder": "software" if s.hw_decoder == "none" else "vulkan",
        "pacing": s.pacing,
        "upscale": s.upscale,
        "fsr_sharpness": f"{s.fsr_sharpness:g}",
        "fsr_denoise": int(s.fsr_denoise),
        "clarity": int(s.clarity),
        "fit": s.fit,
        "upscale_to": {"screen": 0, "1440": 1440}[s.upscale_to],
        "color": s.color,
        "hdr": s.hdr,
        "hdr_sdr": s.hdr_sdr,
        "hide_broken": int(s.hide_broken),
        "recovery": {"off": 0, "smart": 1, "strong": 2}[s.recovery],
        "present": s.present,
        "boost": int(s.boost),
        "frame_gen": s.frame_gen,
        "overlay_show": s.overlay_show,
        "overlay_place": OVERLAY_PLACES.index(s.overlay_place),
        "overlay_size": s.overlay_size,
        "cc_buttons": s.cc_buttons,
        "dualsense": int(s.dualsense),
        "motion": int(s.motion),
        "vibration": s.vibration,
        "triggers": s.triggers,
        "light_bar": s.light_bar,
        "stick_rest": s.stick_rest,
        "sound": s.sound,
        "mic": int(s.mic),
        "mic_start": int(s.mic_start),
        "mic_device": s.mic_device,
        "volume": s.volume,
        "latency_test": int(s.latency_test),
        "exp_launch_rtt_ms": s.exp_launch_rtt_ms,
        "exp_start_bitrate": int(s.exp_start_bitrate),
        "exp_bitrate_nudge": int(s.exp_bitrate_nudge),
    }


def _text(lines: dict) -> str:
    out = []
    for k, v in lines.items():
        for item in v if isinstance(v, list) else [v]:  # a list: the key repeated
            out.append(f"{k}={item}\n")
    return "".join(out) + "END\n"


def connect_config(console: Console, host: dict, s: StreamSettings, extra: dict | None = None) -> str:
    """The engine's stdin for a direct stream on the home network."""
    regist_key = bytes(host["regist_key"])[:16].ljust(16, b"\0")
    return _text({
        "host": console.host,
        "regist_key": regist_key.hex(),
        "morning": bytes(host["rp_key"]).hex(),
        "ps5": "1" if int(host.get("target", 1000100)) >= 1000000 else "0",
        **_stream_lines(s),
        **(extra or {}),
    })


def psn_config(account, duid: str, s: StreamSettings, extra: dict | None = None) -> str:
    """The engine's stdin for a stream through PSN (from anywhere).

    No console keys: the console pairs with this PC over the PSN tunnel as the
    session starts, using the PSN account (libchiaki session.c)."""
    return _text({
        "host": "",
        "ps5": "1",
        "psn_token": account.auth_token,
        "psn_account_id": account.account_id,
        "duid": duid,
        **_stream_lines(s),
        **(extra or {}),
    })
