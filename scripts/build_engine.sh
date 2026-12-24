#!/usr/bin/env bash
# Build PSRelay's streaming engine in an MSYS2 UCRT64 shell (CI: .github/workflows/engine.yml).
# Output: dist/engine/ with psrelay-engine.exe and the DLLs it needs.
set -euo pipefail
cd "$(dirname "$0")/.."
CHIAKI_REF="${CHIAKI_REF:-v1.10.1}"   # the libchiaki version, same as the bundled chiaki-ng
SRC=build/chiaki-ng-src
if [ ! -f "$SRC/lib/CMakeLists.txt" ]; then
	rm -rf "$SRC"
	git clone --depth 1 --branch "$CHIAKI_REF" --recurse-submodules --shallow-submodules \
		https://github.com/streetpea/chiaki-ng.git "$SRC"
fi
# PSRelay's changes to libchiaki's PSN requests (retry on a fresh connection,
# IPv4, no hanging revocation checks): see scripts/patch_libchiaki.py.
python3 scripts/patch_libchiaki.py "$SRC"
cmake -S engine -B build/engine -G Ninja -DCMAKE_BUILD_TYPE=Release -DCHIAKI_SRC="$PWD/$SRC"
cmake --build build/engine --target psrelay-engine -- -k 0

OUT=dist/engine
rm -rf "$OUT" && mkdir -p "$OUT"
cp build/engine/psrelay-engine.exe "$OUT/"
# Every DLL the engine imports, recursively: anything that isn't part of
# Windows comes from the MSYS2 prefix. (A missing DLL makes Windows show an
# error box at start-up, which is why this walks the PE imports itself.)
python3 - "$OUT" "$(cygpath -w "$MINGW_PREFIX/bin")" <<'PY'
import os, subprocess, sys
out, mingw = sys.argv[1], sys.argv[2]  # native Windows Python: Windows paths
sysdir = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "System32")
todo = [f for f in os.listdir(out) if f.lower().endswith((".exe", ".dll"))]
seen = {f.lower() for f in todo}
while todo:
    f = todo.pop()
    txt = subprocess.run(["objdump", "-p", os.path.join(out, f)], capture_output=True, text=True).stdout
    for line in txt.splitlines():
        line = line.strip()
        if not line.startswith("DLL Name:"):
            continue
        dll = line.split(":", 1)[1].strip()
        if dll.lower() in seen or dll.lower().startswith(("api-ms-", "ext-ms-")):
            continue
        seen.add(dll.lower())
        src = os.path.join(mingw, dll)
        if os.path.isfile(src):
            subprocess.run(["cp", src, out], check=True)
            todo.append(dll)
        elif not os.path.isfile(os.path.join(sysdir, dll)):
            sys.exit(f"missing DLL {dll} (needed by {f})")
print(f"bundled {len(os.listdir(out))} files")
PY
# sdl2-compat loads SDL3 at run time
[ -f "$MINGW_PREFIX/bin/SDL3.dll" ] && cp "$MINGW_PREFIX/bin/SDL3.dll" "$OUT/" || true
# Must start with nothing but Windows on PATH (users don't have MSYS2).
PATH="/c/Windows/System32:/c/Windows" /usr/bin/timeout 30 "$OUT/psrelay-engine.exe" --version
cp "$SRC/COPYING" "$OUT/LICENSE-libchiaki.txt"
cp engine/LICENSE-FidelityFX-FSR.txt "$OUT/"
{
	echo "PSRelay streaming engine"
	echo "Built on libchiaki from chiaki-ng $CHIAKI_REF (AGPL-3.0): https://github.com/streetpea/chiaki-ng/tree/$CHIAKI_REF"
	echo "FFmpeg and libplacebo are LGPL/GPL; see their projects for sources."
} > "$OUT/README-engine.txt"
du -sh "$OUT"
ls "$OUT"
