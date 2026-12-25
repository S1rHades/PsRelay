"""Startup check for a built PSRelay, run the way a real user gets it.

Every file is given the "downloaded from the internet" mark (Zone.Identifier,
ZoneId=3), as Windows Explorer adds when extracting a downloaded zip. Then:

  1. With PSRelay's unblock step turned off, record whether startup fails
     (reproduces the v1.0/v1.1 crash; informational only).
  2. With it on, `PSRelay.exe --self-test` must load the window backend
     (.NET, WinForms, WebView2 bindings) and SDL, and exit 0.

Each run has a hard timeout, so an error dialog can never hang CI.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "PSRelay"
EXE = DIST / "PSRelay.exe"
REPORT = Path(os.environ.get("APPDATA", "")) / "PSRelay" / "self-test.txt"
TIMEOUT = 60


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def mark_as_downloaded() -> int:
    n = 0
    for p in DIST.rglob("*"):
        if p.is_file():
            with open(str(p) + ":Zone.Identifier", "w") as f:
                f.write("[ZoneTransfer]\r\nZoneId=3\r\n")
            n += 1
    return n


def count_marked() -> int:
    return sum(1 for p in DIST.rglob("*") if p.is_file() and os.path.exists(str(p) + ":Zone.Identifier"))


def run(skip_unblock: bool) -> int:
    if REPORT.exists():
        REPORT.unlink()
    env = dict(os.environ, PSRELAY_SKIP_UNBLOCK="1" if skip_unblock else "0")
    log(f"starting PSRelay.exe --self-test (unblock {'off' if skip_unblock else 'on'})")
    try:
        code = subprocess.run([str(EXE), "--self-test"], env=env, timeout=TIMEOUT).returncode
    except subprocess.TimeoutExpired:
        log(f"no exit after {TIMEOUT}s (probably an error dialog); killed")
        subprocess.run(["taskkill", "/F", "/T", "/IM", "PSRelay.exe"], capture_output=True)
        code = 999
    log(f"exit code {code}")
    if REPORT.exists():
        print(REPORT.read_text(encoding="utf-8", errors="replace"), flush=True)
    else:
        log("no self-test report was written (crashed before reaching PSRelay's code)")
    return code


def update_swap_test(install_root: Path | None = None) -> bool:
    """End-to-end: install a copy, start it FROM its own folder (as a double-
    click does), let it apply a staged update to itself, and check the swap.

    install_root: put the installed copy there instead of next to the updates
    folder, e.g. on another drive (updates are unpacked on C: under
    %LOCALAPPDATA%; PSRelay may live on D:)."""
    import shutil
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix="psrelay-update-"))
    root = Path(tempfile.mkdtemp(prefix="psrelay-install-", dir=install_root)) if install_root else tmp
    install = root / "apps" / "PSRelay"
    updates = tmp / "updates"
    staged = updates / "staging" / "PSRelay"
    shutil.copytree(DIST, install)
    # Like an update made of parts: the big components aren't in the new
    # build, they're carried over from the installed copy.
    carry = [c for c in ("chiaki-ng", "engine") if (DIST / c).is_dir()]
    shutil.copytree(DIST, staged, ignore=lambda d, names: carry if Path(d) == DIST else [])
    (staged / "NEW-BUILD.txt").write_text("staged")
    log(f"update test: starting {install / 'PSRelay.exe'} with its own folder as the current directory")
    subprocess.run([str(install / "PSRelay.exe"), "--apply-staged", str(staged), "--updates-dir", str(updates),
                    "--carry", ",".join(carry)],
                   cwd=str(install), timeout=2 * TIMEOUT)  # it runs the new build once first
    ok = False
    text = ""
    for _ in range(80):  # up to 40 s for the helper to finish
        try:
            text = (updates / "update.log").read_text(errors="replace") if (updates / "update.log").exists() else ""
        except PermissionError:
            text = ""  # the helper is writing it right now: read it on the next pass
        if "update installed" in text or "update failed" in text:
            break
        time.sleep(0.5)
    else:  # no outcome: is the helper still at it, and how far did it get?
        helper = subprocess.run(["tasklist", "/FI", "IMAGENAME eq powershell.exe"], capture_output=True, text=True).stdout
        there = [str(p.relative_to(install.parent)) for f in (install, install.with_name("PSRelay.old")) for p in (f, f / "chiaki-ng", f / "engine") if p.exists()]
        log(f"no outcome in update.log. Folders there: {there}\n{helper}")
    subprocess.run(["taskkill", "/F", "/T", "/IM", "PSRelay.exe"], capture_output=True)  # the relaunched app
    print(text, flush=True)
    ok = "update installed" in text and (install / "NEW-BUILD.txt").exists() and (install.parent / "PSRelay.old").exists()
    for c in carry:  # carried over, not lost
        ok = ok and (install / c).is_dir() and any((install / c).iterdir())
    log("update test: " + ("PASS (folder swapped, old copy kept, carried over: " + (", ".join(carry) or "nothing") + ")" if ok else "FAIL"))
    return ok


def main() -> int:
    if not EXE.exists():
        log(f"missing {EXE}")
        return 2
    log(f"marked {mark_as_downloaded()} files as downloaded")
    code = run(skip_unblock=True)
    log("REPRODUCED the downloaded-zip crash without the fix" if code != 0 else "without the fix it still started on this machine")

    log(f"marked {mark_as_downloaded()} files as downloaded")
    code = run(skip_unblock=False)
    log(f"files still marked afterwards: {count_marked()}")
    if code != 0:
        log("FAIL: PSRelay doesn't start from a downloaded-style build")
        return 1
    log("startup: PASS")
    if (DIST / "chiaki-ng").is_dir():
        diag = Path(os.environ.get("APPDATA", "")) / "PSRelay" / "diagnostics.txt"
        subprocess.run([str(EXE), "--dry-run"], timeout=TIMEOUT)
        text = diag.read_text(encoding="utf-8", errors="replace") if diag.exists() else ""
        print(text, flush=True)
        if str(DIST / "chiaki-ng") not in text:
            log("FAIL: PSRelay didn't pick up its built-in chiaki-ng")
            return 1
        log("built-in chiaki-ng: found and used")
    eng = DIST / "engine" / "psrelay-engine.exe"
    if eng.is_file():
        # The engine's DLLs must all be in the zip (no MSYS2 on users' PCs).
        p = subprocess.run([str(eng), "--version"], capture_output=True, text=True, timeout=TIMEOUT,
                           env={k: v for k, v in os.environ.items() if k.upper() != "PATH"} | {"PATH": r"C:\Windows\System32;C:\Windows"})
        print(p.stdout, p.stderr, flush=True)
        if "psrelay-engine" not in p.stdout:
            log(f"FAIL: the built-in streaming engine doesn't start (exit {p.returncode})")
            return 1
        log("built-in streaming engine: starts")
    if not update_swap_test():
        return 1
    # Installed on another drive than the updates folder (the runner's
    # checkout is on D:, temp on C:): the new version must still go in.
    import tempfile

    other = Path.cwd()
    if other.drive and other.drive.lower() != Path(tempfile.gettempdir()).drive.lower():
        log(f"update test on another drive: installing under {other}")
        if not update_swap_test(install_root=other):
            log("FAIL: updating PSRelay on another drive")
            return 1
    else:
        log("update test on another drive: skipped (only one drive here)")
    log("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
