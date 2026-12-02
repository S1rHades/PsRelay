""""Upscale to" 2K/4K on a screen smaller than that (like the laptop's
1200p panel): draws the same detailed picture as a stream would at the
screen's size, then built at 2K and 4K and fitted back, and prints a zoomed
crop of each in the log so they can be compared side by side.

    python scripts/engine_upscale_preview.py <engine.exe> <video.h265>
"""

import base64
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from engine_selftest import read_ppm  # noqa: E402


def draw(engine, video, out, extra):
    Path(out).unlink(missing_ok=True)
    p = subprocess.run([engine, "--test-file", video, "--test-codec", "h265", "--test-frames", "10",
                        "--test-dump", out, "--upscale", "fsr", *extra], capture_output=True, text=True, timeout=600)
    assert "TEST_OK" in p.stdout, p.stdout + p.stderr[-2000:]
    return read_ppm(Path(out)), p.stderr


def crop_zoom(w, h, px, cx=0.62, cy=0.32, cw=240, ch=135, z=2):
    """A 240x135 crop (moving text and edges in testsrc2), each pixel shown 2x2."""
    x0, y0 = int(cx * w) - cw // 2, int(cy * h) - ch // 2
    out = bytearray()
    for y in range(ch * z):
        for x in range(cw * z):
            i = ((y0 + y // z) * w + (x0 + x // z)) * 3
            out += bytes(px[i:i + 3])
    return cw * z, ch * z, out


def show(name, w, h, data):
    blob = base64.b64encode(zlib.compress(f"P6\n{w} {h}\n255\n".encode() + bytes(data), 9)).decode()
    print(f"PICTURE_BEGIN {name}")
    for k in range(0, len(blob), 4000):
        print(blob[k:k + 4000])
    print("PICTURE_END")


def main():
    engine, video = sys.argv[1], sys.argv[2]
    for name, extra in (("screen", []), ("2k", ["--upscale-to", "1440"]), ("4k", ["--upscale-to", "2160"])):
        (w, h, px), err = draw(engine, video, f"up-{name}.ppm", extra)
        built = [l for l in err.splitlines() if "picture built at" in l or "upscale to" in l]
        print(f"{name}: {w}x{h} {built[:1]}")
        show(name, *crop_zoom(w, h, px))
    print("UPSCALE PREVIEW PASSED")


if __name__ == "__main__":
    main()
