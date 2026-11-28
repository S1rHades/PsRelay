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
cmake -S engine -B build/engine -G Ninja -DCMAKE_BUILD_TYPE=Release -DCHIAKI_SRC="$PWD/$SRC"
cmake --build build/engine --target psrelay-engine -- -k 0

OUT=dist/engine
rm -rf "$OUT" && mkdir -p "$OUT"
cp build/engine/psrelay-engine.exe "$OUT/"
# Every non-system DLL the engine loads, from the MSYS2 prefix.
ldd "$OUT/psrelay-engine.exe" | awk '{print $3}' | grep -i "^/mingw64/" | sort -u | while read -r dll; do
	cp "$dll" "$OUT/"
done
cp "$SRC/COPYING" "$OUT/LICENSE-libchiaki.txt"
{
	echo "PSRelay streaming engine"
	echo "Built on libchiaki from chiaki-ng $CHIAKI_REF (AGPL-3.0): https://github.com/streetpea/chiaki-ng/tree/$CHIAKI_REF"
	echo "FFmpeg and libplacebo are LGPL/GPL; see their projects for sources."
} > "$OUT/README-engine.txt"
du -sh "$OUT"
ls "$OUT"
