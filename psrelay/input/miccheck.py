"""Mic check (v2.40): how loud the microphone is, for Settings, before a stream.

Only the loudness leaves this file: no sound is kept, written or sent."""

from __future__ import annotations

import time
from array import array
from typing import Callable

RATE = 48000
CHUNK = 2048  # about 23 levels a second


def pick(names: list[str], wanted: str = "") -> str | None:
    """The input the stream will use (engine/mic.h mic_pick): the one named in
    the config, else a DualSense's own, else None = Windows' default."""
    for n in names:
        if wanted and wanted.lower() in n.lower():
            return n
    for n in names:
        if "Xbox" not in n and ("Wireless Controller" in n or "DualSense" in n):
            return n
    return None


def names() -> list[str] | None:
    """The microphones Windows has, as the engine will see them. None: couldn't ask."""
    try:
        from pygame._sdl2 import audio, sdl2

        sdl2.init_subsystem(sdl2.INIT_AUDIO)
        # As StreamSettings keeps a name: single spaces, 120 characters.
        return list(dict.fromkeys(" ".join(n.split())[:120] for n in audio.get_audio_device_names(True)))
    except Exception:
        return None


def level(samples) -> int:
    """0 to 100 for one chunk of 16-bit samples: -50 dB and quieter is 0, full volume 100."""
    import math

    top = max(max(samples, default=0), -min(samples, default=0))
    return round(max(0.0, min(1.0, 1 + 20 * math.log10(max(top, 1) / 32768) / 50)) * 100)


class MicCheck:
    def __init__(self, on_level: Callable[[int], None]):
        self.on_level = on_level
        self.dev = None

    def start(self, wanted: str = "") -> str:
        """Open the microphone and report its level until stop(). Returns its name; raises when there is none."""
        import pygame
        from pygame._sdl2 import audio

        self.stop()
        pygame.mixer.init(RATE)  # starts Windows' sound for this process; stop() ends it
        names = audio.get_audio_device_names(True)
        if not names:
            raise OSError("no microphone")
        name = pick(names, wanted)
        last = [0.0]

        def got(_dev, data):
            now = time.monotonic()
            if now - last[0] < 0.03:  # some drivers hand over several chunks at once
                return
            last[0] = now
            samples = array("h")
            samples.frombytes(bytes(data))
            self.on_level(level(samples))

        self.dev = audio.AudioDevice(devicename=name or names[0], iscapture=True, frequency=RATE, audioformat=audio.AUDIO_S16,
                                     numchannels=1, chunksize=CHUNK, allowed_changes=0, callback=got)
        self.dev.pause(0)
        return name or "Windows' default microphone"

    def stop(self) -> None:
        dev, self.dev = self.dev, None
        if dev:
            dev.close()
            import pygame

            pygame.mixer.quit()
