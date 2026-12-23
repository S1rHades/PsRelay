"""Function names for the CRASH lines of an engine log (engine/crash.h).

    python scripts/read_crash.py psrelay-engine.exe engine-20261223.log
    python scripts/read_crash.py psrelay-engine.exe --selftest     (CI, Windows)

The exe must be the one that crashed: take it from that version's release zip
(PSRelay/engine/). It needs addr2line for Windows programs: MSYS2 has it; on
Ubuntu it's in binutils-mingw-w64-x86-64. Other files' offsets stay as they
are (their DLLs carry no names).
"""
import gzip
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

LINE = re.compile(r"^CRASH #(\d+) (\S+)\+0x([0-9a-f]+)")


def image_base(exe: Path) -> int:
    with open(exe, "rb") as f:
        head = f.read(4096)
    pe = struct.unpack_from("<I", head, 0x3C)[0]
    return struct.unpack_from("<Q", head, pe + 24 + 24)[0]  # PE32+ optional header


def names(exe: Path, log: str) -> list[str]:
    tool = shutil.which("x86_64-w64-mingw32-addr2line") or shutil.which("addr2line")
    if not tool:
        sys.exit("addr2line isn't installed (see the top of this file)")
    out = []
    for line in log.splitlines():
        m = LINE.match(line)
        if m and m[2].lower() == exe.name.lower():
            # Past the first, a frame is where a call returns to: step back into the call.
            pc = image_base(exe) + int(m[3], 16) - (m[1] != "0")
            name = subprocess.run([tool, "-f", "-e", str(exe), hex(pc)], capture_output=True, text=True).stdout.split("\n")[0]
            line = f"{line}  {name.strip()}"
        if line.startswith("CRASH"):
            out.append(line)
    return out


def selftest(exe: Path) -> None:
    for how, code in (("main", 0xC0000005), ("thread", 0xC0000005), ("abort", 3)):
        p = subprocess.run([str(exe), "--test-crash", how], capture_output=True, text=True, timeout=60)
        got = "\n".join(names(exe, p.stdout))
        print(f"-- {how}: exit {p.returncode:#x}\n{got}")
        assert p.returncode == code, "the exit code says what happened"
        assert f"CRASH code=0x{code:08X} " in got
        assert "test_crash_here" in got, "the function that crashed is named"
        assert "ntdll.dll" in got.lower(), "the whole stack was walked, down to where the thread began"
    print("CRASH_OK")


if __name__ == "__main__":
    exe = Path(sys.argv[1])
    if sys.argv[2] == "--selftest":
        selftest(exe)
    else:
        log = Path(sys.argv[2])  # uploaded logs over 256 KB are gzipped
        with (gzip.open if log.suffix == ".gz" else open)(log, "rt", encoding="utf-8", errors="replace") as f:
            print("\n".join(names(exe, f.read())) or "No CRASH lines in this log.")
