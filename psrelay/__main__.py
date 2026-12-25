"""Entry point: `python -m psrelay` (or PSRelay.exe).

  --dump-chiaki-settings   show where chiaki-ng keeps its settings, and what's in them
  --dry-run                show the stream settings and consoles PSRelay would use, then exit
  --debug                  open the WebView devtools

PSRelay.exe is a windowed app with no console, so the first two also save
their output to %APPDATA%\\PSRelay\\diagnostics.txt.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict


def diagnostics(dump: bool, dry_run: bool) -> list[str]:
    from .core import chiaki
    from .core.config import AppConfig

    cfg = AppConfig.load()
    exe = chiaki.find_chiaki(cfg.chiaki_path)
    lines = [f"chiaki-ng: {exe or 'NOT FOUND'}"]
    if dump:
        store = chiaki.detect_store(exe)
        lines.append(f"settings store: {store.describe()}")
        lines.append(json.dumps(store.dump(), indent=2, default=str))
        lines.append(f"registered consoles: {chiaki.list_registered(exe) if exe else []}")
    if dry_run:
        lines.append(f"stream settings: {json.dumps(asdict(cfg.stream))}")
        lines += [f"console: {c.name} ({c.host or 'PSN only'})" for c in cfg.consoles]
    return lines


def self_test() -> int:
    """Load everything the window needs, without opening one. Exit code 0 = OK.

    CI runs this on a build whose files carry the "downloaded from the
    internet" mark, which is what a real user's extracted zip looks like.
    """
    from .core.config import app_dir

    lines = []
    try:
        import webview  # noqa: F401

        lines.append("pywebview: ok")
        if sys.platform == "win32":
            import clr  # noqa: F401  (pythonnet → .NET)

            lines.append("pythonnet/.NET: ok")
            from webview.platforms import winforms  # noqa: F401

            lines.append("WinForms backend: ok")
        from .input import gamepad  # noqa: F401
        from pygame._sdl2 import controller  # noqa: F401  (loads pygame and SDL, as the controller reader does)

        lines.append("pygame/SDL2: ok")
        code = 0
    except Exception as e:  # report, don't crash
        import traceback

        lines.append("FAILED: " + "".join(traceback.format_exception_only(type(e), e)).strip())
        lines.append(traceback.format_exc())
        code = 1
    report = app_dir() / "self-test.txt"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if sys.stdout:
        sys.stdout.write("\n".join(lines) + "\n")
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="psrelay")
    p.add_argument("--dump-chiaki-settings", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--debug", action="store_true")
    p.add_argument("--self-test", action="store_true", help="load the window backend (.NET/WebView2) and exit")
    # CI only: run the real folder swap with an already-staged build.
    p.add_argument("--apply-staged", metavar="FOLDER", help=argparse.SUPPRESS)
    p.add_argument("--updates-dir", metavar="FOLDER", help=argparse.SUPPRESS)
    p.add_argument("--carry", default="", help=argparse.SUPPRESS)
    args = p.parse_args(argv)

    if args.apply_staged:
        from pathlib import Path

        from .core import updater

        carry = [c for c in args.carry.split(",") if c]
        updater.apply(Path(args.apply_staged), Path(args.updates_dir or updater.updates_dir()), carry)
        return 0

    if args.self_test:
        code = self_test()
        # Exit hard: after a failed .NET load the interpreter can hang on
        # shutdown, and a self-test must always finish.
        import os

        sys.stdout and sys.stdout.flush()
        os._exit(code)

    if args.dump_chiaki_settings or args.dry_run:
        from .core.config import app_dir

        text = "\n".join(diagnostics(args.dump_chiaki_settings, args.dry_run)) + "\n"
        report = app_dir() / "diagnostics.txt"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(text, encoding="utf-8")
        if sys.stdout:
            sys.stdout.write(text + f"(saved to {report})\n")
        return 0

    from .ui.app import run

    run(debug=args.debug)
    return 0


if __name__ == "__main__":
    sys.exit(main())
