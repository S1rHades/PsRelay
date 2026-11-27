"""PyInstaller entry point (the package itself uses relative imports).

Before anything loads .NET, PSRelay removes the "downloaded from the
internet" mark (the Zone.Identifier stream, a.k.a. Mark of the Web) from its
own files. Windows copies that mark onto every file extracted from a
downloaded zip, and .NET Framework then refuses to load pythonnet's DLLs,
which crashes startup with "Failed to resolve Python.Runtime.Loader.Initialize".
This is what right-click → Properties → Unblock does, limited to PSRelay's
own folder.
"""

import os
import sys


def unblock_own_files() -> int:
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return 0
    if os.environ.get("PSRELAY_SKIP_UNBLOCK") == "1":  # CI uses this to reproduce the bug
        return 0
    base = os.path.dirname(os.path.abspath(sys.executable))
    marked = os.path.join(base, "_internal", "pythonnet", "runtime", "Python.Runtime.dll") + ":Zone.Identifier"
    if not (os.path.exists(sys.executable + ":Zone.Identifier") or os.path.exists(marked)):
        return 0  # nothing marked: skip the folder walk, keep startup fast
    removed = 0
    for root, _dirs, files in os.walk(base):
        for name in files:
            try:
                os.remove(os.path.join(root, name) + ":Zone.Identifier")
                removed += 1
            except OSError:
                pass
    return removed


def leave_install_folder() -> None:
    """Run from the settings folder, not the install folder.

    Double-clicking PSRelay.exe makes its folder the current directory, and
    child processes (WebView2, the updater) inherit it. Windows can't rename
    a folder that is any process's current directory, which broke updates.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    target = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "PSRelay")
    try:
        os.makedirs(target, exist_ok=True)
        os.chdir(target)
    except OSError:
        pass


if __name__ == "__main__":
    unblock_own_files()
    leave_install_folder()
    from psrelay.__main__ import main

    sys.exit(main())
