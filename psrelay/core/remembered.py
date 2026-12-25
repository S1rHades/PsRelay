"""What the pages remember between starts (v2.42): messages, ticks, the week card.

The TV's page keeps these in its browser storage. On Windows the window is
private (the PSN sign-in shares that setting), which keeps nothing, so they
live in %APPDATA%\\PSRelay\\remembered.json and fill the storage at each start."""

from __future__ import annotations

import json
import logging
import os
import threading

from .config import app_dir

_LOCK = threading.Lock()


def _read() -> dict[str, str]:
    try:
        d = json.loads((app_dir() / "remembered.json").read_bytes())
    except (FileNotFoundError, ValueError):  # the first time, or damaged
        return {}
    return {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}


def load() -> dict[str, str] | None:
    """None: the file is busy. The page then saves nothing until the next start, so it can't replace the old messages."""
    try:
        with _LOCK:
            return _read()
    except OSError:
        return None


def keep(key: str, value: str) -> None:
    path = app_dir() / "remembered.json"
    try:
        with _LOCK:
            d = _read()  # busy (a backup, an antivirus): not replaced
            d[str(key)] = str(value)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(d), encoding="utf-8")
            os.replace(tmp, path)
    except OSError as e:
        logging.getLogger("psrelay").warning("remembered.json couldn't be written: %r", e)
