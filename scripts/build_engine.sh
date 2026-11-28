#!/usr/bin/env bash
# Build PSRelay's streaming engine in an MSYS2 MINGW64 shell (CI: .github/workflows/engine.yml).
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
# PSN connections: libchiaki gives each request to Sony's servers 10 s (5 s
# for the console list). On slower routes to Sony that's not enough: a user's
# log showed the console reachable and answering, then the attempt abandoned
# because Sony's server took >10 s to acknowledge it. Allow 30 s (15 s).
HP="$SRC/lib/src/remote/holepunch.c"
sed -i 's/CURLOPT_TIMEOUT, 10L)/CURLOPT_TIMEOUT, 30L)/g; s/CURLOPT_TIMEOUT, 5L)/CURLOPT_TIMEOUT, 15L)/g' "$HP"
if grep -q "CURLOPT_TIMEOUT, 10L)" "$HP"; then echo "PSN timeout patch didn't apply" >&2; exit 1; fi
echo "PSN request timeouts: $(grep -c 'CURLOPT_TIMEOUT, 30L)' "$HP") raised to 30 s"
cmake -S engine -B build/engine -G Ninja -DCMAKE_BUILD_TYPE=Release -DCHIAKI_SRC="$PWD/$SRC"
cmake --build build/engine --target psrelay-engine -- -k 0

OUT=dist/engine
rm -rf "$OUT" && mkdir -p "$OUT"
cp build/engine/psrelay-engine.exe "$OUT/"
# Every DLL the engine imports, recursively: anything that isn't part of
# Windows comes from the MSYS2 prefix. (A missing DLL makes Windows show an
# error box at start-up, which is why this walks the PE imports itself.)
python3 - "$OUT" "$(cygpath -w /mingw64/bin)" <<'PY'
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
[ -f /mingw64/bin/SDL3.dll ] && cp /mingw64/bin/SDL3.dll "$OUT/" || true
# Must start with nothing but Windows on PATH (users don't have MSYS2).
PATH="/c/Windows/System32:/c/Windows" /usr/bin/timeout 30 "$OUT/psrelay-engine.exe" --version
cp "$SRC/COPYING" "$OUT/LICENSE-libchiaki.txt"
{
	echo "PSRelay streaming engine"
	echo "Built on libchiaki from chiaki-ng $CHIAKI_REF (AGPL-3.0): https://github.com/streetpea/chiaki-ng/tree/$CHIAKI_REF"
	echo "FFmpeg and libplacebo are LGPL/GPL; see their projects for sources."
} > "$OUT/README-engine.txt"
du -sh "$OUT"
ls "$OUT"
