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


def _lum(w, px, x, y):
    i = (y * w + x) * 3
    return 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2]


def detail(ref, out, cx, cy, size=(400, 200)):
    """Fine detail down the picture (what Stretch enlarges) in a region of the
    1080p picture centred at (cx, cy), against the same picture shown 1:1:
    - kept: mean luma step between rows, per source row, as % of the 1:1's;
    - ringing: mean amount a pixel goes beyond the darkest/brightest of the
      1:1 pixels it is made from (+-1 row), as % of the 1:1's mean step.
    Sharp = kept near or above 100 with little ringing."""
    (rw, rh, rpx, rtop), (ow, oh, opx) = ref, out
    sy = 1200 / 1080
    x0, x1 = int(cx * 1920) - size[0] // 2, int(cx * 1920) + size[0] // 2
    y0, y1 = int(cy * 1080) - size[1] // 2, int(cy * 1080) + size[1] // 2
    ref_step = sum(abs(_lum(rw, rpx, x, rtop + y + 1) - _lum(rw, rpx, x, rtop + y))
                   for y in range(y0, y1) for x in range(x0, x1, 2))
    n_ref = (y1 - y0) * len(range(x0, x1, 2))
    step = ring = 0.0
    n = 0
    for oy in range(int(y0 * sy), int(y1 * sy)):
        src = oy / sy
        lo, hi = int(src) - 1, int(src) + 2
        for x in range(x0, x1, 2):
            c = _lum(ow, opx, x, oy)
            step += abs(_lum(ow, opx, x, oy + 1) - c)
            near = [_lum(rw, rpx, x, rtop + r) for r in range(lo, hi + 1)]
            ring += max(0.0, c - max(near), min(near) - c)
            n += 1
    mean_ref = ref_step / n_ref
    return step / n * sy / mean_ref * 100, ring / n / max(mean_ref, 1e-6) * 100


def stretch(engine, video):
    """Picture fit: Stretch on a 1920x1200 screen (the laptop): the 1080p
    picture enlarged 11% taller, the width unchanged. Each way of enlarging
    it, with FSR's sharpening (RCAS) as streamed, against the same picture
    shown 1:1 (Fit), on the detailed parts of the test picture."""
    zones = (("hud", 0.25, 0.36), ("redblue", 0.25, 0.60), ("rings", 0.72, 0.30))
    w, h, px = draw(engine, video, "stretch-fit.ppm", ["--test-window", "1920x1200", "--test-dump-size", "1920x1200"])[0]
    ref = (w, h, px, 60)
    for zname, cx, cy in zones:
        show(f"stretch-fit-{zname}", *crop_zoom(w, h, px, cx=cx, cy=(60 + cy * 1080) / 1200))
    for name in ("easu", "lanczos", "ewa", "spline"):
        (w, h, px), _ = draw(engine, video, f"stretch-{name}.ppm",
                             ["--test-window", "1920x1200", "--test-dump-size", "1920x1200",
                              "--fit", "stretch", "--stretch-scaler", name])
        res = []
        for zname, cx, cy in zones:
            kept, ring = detail(ref, (w, h, px), cx, cy)
            res.append(f"{zname} kept {kept:.0f}% ringing {ring:.1f}%")
            show(f"stretch-{name}-{zname}", *crop_zoom(w, h, px, cx=cx, cy=cy))
        print(f"stretch {name}: " + "; ".join(res))
    print("STRETCH PREVIEW PASSED")


if __name__ == "__main__":
    main()
