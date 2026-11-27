"""Entry point: `python -m psrelay` (or PSRelay.exe).

  --dump-chiaki-settings   show where chiaki-ng keeps its settings, and what's in them
  --dry-run                show the settings and command PSRelay would use, then exit
  --debug                  open the WebView devtools

PSRelay.exe is a windowed app with no console, so the first two also save
their output to %APPDATA%\\PSRelay\\diagnostics.txt.
"""

from __future__ import annotations

import argparse
import json
import sys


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
        lines.append(f"would write: {json.dumps(chiaki.to_chiaki_values(cfg.stream))}")
        for c in cfg.consoles:
            lines.append(f"would run: {chiaki.build_stream_command(exe or chiaki.Path('chiaki.exe'), c, cfg)}")
    return lines


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="psrelay")
    p.add_argument("--dump-chiaki-settings", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--debug", action="store_true")
    args = p.parse_args(argv)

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
