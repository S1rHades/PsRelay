"""Draws a detailed test picture as-is and as the Control Center's frosted
background, checks the blur is smooth, and prints both (small, compressed) in
the log so they can be looked at.

    python scripts/engine_blur_preview.py <engine.exe> <video.h265>
"""

import base64
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from engine_selftest import read_ppm  # noqa: E402


def run(engine, video, out, blur):
    Path(out).unlink(missing_ok=True)
    args = [engine, "--test-file", video, "--test-codec", "h265", "--test-frames", "10", "--test-dump", out] + (["--test-blur"] if blur else [])
    p = subprocess.run(args, capture_output=True, text=True, timeout=300)
    assert "TEST_OK" in p.stdout, p.stdout + p.stderr[-2000:]
    return read_ppm(Path(out))


def roughness(w, h, px):
    """Mean absolute difference between neighbouring pixels: high for sharp
    detail or blocky steps, low for a smooth blur."""
    total = n = 0
    for y in range(0, h - 1, 2):
        for x in range(0, w - 1, 2):
            i = (y * w + x) * 3
            j = i + 3
            k = i + w * 3
            total += abs(px[i] - px[j]) + abs(px[i] - px[k])
            n += 2
    return total / n


def dump(name, w, h, px):
    sw, sh = w // 2, h // 2
    small = bytearray()
    for y in range(sh):
        for x in range(sw):
            i = ((y * 2) * w + x * 2) * 3
            small += bytes(px[i:i + 3])
    blob = base64.b64encode(zlib.compress(f"P6\n{sw} {sh}\n255\n".encode() + bytes(small), 9)).decode()
    print(f"PICTURE_BEGIN {name}")
    for k in range(0, len(blob), 4000):
        print(blob[k:k + 4000])
    print("PICTURE_END")


def main():
    engine, video = sys.argv[1], sys.argv[2]
    w, h, sharp = run(engine, video, "detail.ppm", False)
    bw, bh, blur = run(engine, video, "blur.ppm", True)
    r_sharp, r_blur = roughness(w, h, sharp), roughness(bw, bh, blur)
    print(f"picture {w}x{h}: roughness {r_sharp:.2f} as sent, {r_blur:.2f} frosted")
    dump("as-sent", w, h, sharp)
    dump("frosted", bw, bh, blur)
    # A smooth frosted glass: almost no pixel-to-pixel steps (blotches or
    # shimmer would show up here), and clearly darker than the picture.
    assert r_blur < 1.0, f"the frosted background isn't smooth ({r_blur:.2f})"
    assert sum(blur) < sum(sharp), "the frosted background should be dimmed"
    print("BLUR PREVIEW PASSED")


if __name__ == "__main__":
    main()
