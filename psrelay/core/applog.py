"""PSRelay's own log: %APPDATA%\\PSRelay\\logs\\psrelay.log (rotated, 3 x 1 MB).

What PSRelay did and why (connects, routes, reconnects, how streams ended),
plus any crash in PSRelay itself, with its traceback. Never secrets: keys and
tokens go to the engine over a pipe and are never logged.
"""

from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from .config import app_dir

log = logging.getLogger("psrelay")
_done = False


def setup() -> logging.Logger:
    global _done
    if _done:
        return log
    _done = True
    path = app_dir() / "logs" / "psrelay.log"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        h = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-5s %(threadName)s: %(message)s"))
        log.addHandler(h)
    except OSError:
        pass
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
