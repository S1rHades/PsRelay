"""Play a known test video through psrelay-engine and check the picture.

The video is red on the left half and blue on the right. The engine decodes it
(hardware if available, otherwise software), presents it with Vulkan, then
writes the last frame it rendered. This checks decode, colour conversion,
orientation and presenting, end to end. Exit code 0 = pass.
"""
import subprocess
import sys
from pathlib import Path


def read_ppm(path: Path):
    data = path.read_bytes()
    parts = data.split(b"\n", 3)
    w, h = map(int, parts[1].split())
    return w, h, parts[3]


def avg(px, w, x0, x1, y0, y1):
    s = [0, 0, 0]
    n = 0
    for y in range(y0, y1, 4):
        for x in range(x0, x1, 4):
            i = (y * w + x) * 3
            for c in range(3):
                s[c] += px[i + c]
            n += 1
    return [v / n for v in s]


def main():
    engine, video, codec = sys.argv[1], sys.argv[2], sys.argv[3]
    extra = sys.argv[4:]  # e.g. --test-window 960x540 --upscale enhanced --pacing adaptive
    out = Path("engine-test.ppm")
    out.unlink(missing_ok=True)
    p = subprocess.run([engine, "--test-file", video, "--test-codec", codec, "--test-frames", "10",
                        "--test-dump", str(out), *extra], capture_output=True, text=True, timeout=300)
    print(p.stdout)
    print(p.stderr[-4000:], file=sys.stderr)
    assert "READY" in p.stdout and "FIRST_FRAME" in p.stdout, "engine didn't render"
    assert "TEST_OK" in p.stdout, "engine didn't finish the test"
    if "fsr" in extra:
        # libplacebo must accept and run the FSR 1.0 (RCAS) shader, not fall back.
        assert "FSR sharpening couldn't be set up" not in p.stderr, "FSR shader was rejected"
        assert "upscaling: FSR 1.0" in p.stderr, "FSR wasn't active at the first frame"
    w, h, px = read_ppm(out)
    left = avg(px, w, 0, w // 2 - 8, 0, h)
    right = avg(px, w, w // 2 + 8, w, 0, h)
    print(f"{codec}: {w}x{h} left={left} right={right}")
    assert left[0] > 180 and left[2] < 80, f"left half should be red: {left}"
    assert right[2] > 180 and right[0] < 80, f"right half should be blue: {right}"
    print("ENGINE SELF-TEST PASSED")


if __name__ == "__main__":
    main()
