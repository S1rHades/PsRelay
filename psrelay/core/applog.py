"""PSRelay's own log: %APPDATA%\\PSRelay\\logs\\psrelay-YYYYMMDD.log (14 days kept).

One file per day, appended to and never renamed: renaming (size rotation)
fails on Windows while another PSRelay process still has the file open, and
the logging module then silently drops every line. If today's file can't be
opened at all, a per-process file is used instead.

What PSRelay did and why (connects, routes, reconnects, how streams ended),
plus any crash in PSRelay itself, with its traceback. Never secrets: keys and
tokens go to the engine over a pipe and are never logged.
"""

from __future__ import annotations

import logging
import sys
import threading
import os
import time

from .config import app_dir

log = logging.getLogger("psrelay")
_done = False


def setup() -> logging.Logger:
    global _done
    if _done:
        return log
    _done = True
    logs = app_dir() / "logs"
    day = time.strftime("%Y%m%d")
    try:
        logs.mkdir(parents=True, exist_ok=True)
        _prune(logs)
    except OSError:
        pass
    for name in (f"psrelay-{day}.log", f"psrelay-{day}-{os.getpid()}.log"):
        try:
            h = logging.FileHandler(logs / name, encoding="utf-8")
        except OSError:
            continue
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-5s %(threadName)s: %(message)s"))
        log.addHandler(h)
        break
    log.setLevel(logging.INFO)

    def hook(exc_type, exc, tb):
        log.critical("PSRelay crashed", exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)

    def thread_hook(args):
        log.error("Error in %s", args.thread.name if args.thread else "a thread",
                  exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = hook
    threading.excepthook = thread_hook
    from .. import __version__

    log.info("PSRelay v%s started (%s)", __version__, sys.platform)
    return log


def _prune(logs, keep_days: int = 14) -> None:
    cutoff = time.time() - keep_days * 86400
    for p in logs.glob("psrelay*.log*"):
        try:
            if p.stat().st_mtime < cutoff:
                p.unlink()
        except OSError:
            pass
