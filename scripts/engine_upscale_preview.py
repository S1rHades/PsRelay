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


def crop_zoom(w, h, px, cx=0.72, cy=0.30, cw=240, ch=135, z=2):
    """A 240x135 crop of the zone plate's fine rings, each pixel shown 2x2."""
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
    if len(sys.argv) > 3 and sys.argv[3] == "--chroma":
        return chroma(engine, video)
    if len(sys.argv) > 3 and sys.argv[3] == "--stretch":
        return stretch(engine, video)
    for name, extra in (("screen", []), ("2k", ["--upscale-to", "1440"]), ("4k", ["--upscale-to", "2160"])):
        (w, h, px), err = draw(engine, video, f"up-{name}.ppm", extra)
        built = [l for l in err.splitlines() if "picture built at" in l or "upscale to" in l]
        print(f"{name}: {w}x{h} {built[:1]}")
        show(name, *crop_zoom(w, h, px))
    print("UPSCALE PREVIEW PASSED")


def chroma(engine, video):
    """Colour planes (half size in the stream) enlarged three ways, on a 1080p
    still (tests/assets/chroma-test.png) in a 1920x1200 window, like the
    laptop: crops of coloured HUD text, red/blue text and 3 px red/blue
    stripes, each pixel shown 2x2."""
    for name in ("ewa", "spline", "bilinear"):
        (w, h, px), _ = draw(engine, video, f"chroma-{name}.ppm",
                             ["--test-window", "1920x1200", "--chroma-scaler", name])
        print(f"chroma {name}: {w}x{h}")
        show(f"chroma-{name}-hud", *crop_zoom(w, h, px, cx=0.25, cy=0.36))
        show(f"chroma-{name}-redblue", *crop_zoom(w, h, px, cx=0.25, cy=0.60))
        show(f"chroma-{name}-stripes", *crop_zoom(w, h, px, cx=0.75, cy=0.50))
    print("CHROMA PREVIEW PASSED")


def detail(w, h, px, top, scale):
    """How much fine detail survives, across and down, in the middle of the
    picture (source rows 340-740, columns 660-1260): mean luma step between
    neighbouring pixels. Down is per source row (times the enlargement), so a
    perfect stretch keeps both at the 1:1 picture's values."""
    def lum(x, y):
        i = (y * w + x) * 3
        return 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2]
    y0, y1 = top + int(340 * scale), top + int(740 * scale)
    across = down = 0.0
    n = 0
    for y in range(y0, y1):
        for x in range(660, 1260, 2):
            c = lum(x, y)
            across += abs(lum(x + 1, y) - c)
            down += abs(lum(x, y + 1) - c)
            n += 1
    return across / n, down / n * scale


def stretch(engine, video):
    """Picture fit: Stretch on a 1920x1200 screen (the laptop): the 1080p
    picture enlarged 11% taller, the width unchanged. Each way of enlarging
    it, with FSR's sharpening (RCAS) as streamed, against the same picture
    shown 1:1 (Fit): detail kept across and down, and a zoomed crop of each."""
    (w, h, px), _ = draw(engine, video, "stretch-fit.ppm", ["--test-window", "1920x1200", "--test-dump-size", "1920x1200"])
    ref = detail(w, h, px, 60, 1.0)
    print(f"stretch fit (1:1): across {ref[0]:.2f} down {ref[1]:.2f}")
    show("stretch-fit", *crop_zoom(w, h, px, cx=0.5, cy=0.5))
    for name in ("easu", "lanczos", "ewa", "spline"):
        (w, h, px), err = draw(engine, video, f"stretch-{name}.ppm",
                               ["--test-window", "1920x1200", "--test-dump-size", "1920x1200",
                                "--fit", "stretch", "--stretch-scaler", name])
        a, d = detail(w, h, px, 0, 1200 / 1080)
        print(f"stretch {name}: {w}x{h} across {a:.2f} ({a / ref[0] * 100:.0f}% of 1:1) "
              f"down {d:.2f} ({d / ref[1] * 100:.0f}% of 1:1)")
        show(f"stretch-{name}", *crop_zoom(w, h, px, cx=0.5, cy=0.5))
    print("STRETCH PREVIEW PASSED")


if __name__ == "__main__":
    main()
