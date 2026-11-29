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


def check_control_center(path):
    """The in-stream Control Center was drawn: cards, round controls and text."""
    w, h, px = read_ppm(Path(path))

    def bright(x0, x1, y0, y1):  # share of near-white pixels (text, icons, focus ring)
        n = b = 0
        for y in range(int(y0 * h), int(y1 * h)):
            for x in range(int(x0 * w), int(x1 * w)):
                i = (y * w + x) * 3
                n += 1
                b += px[i] > 200 and px[i + 1] > 200 and px[i + 2] > 200
        return b / max(1, n)

    header = bright(0.08, 0.30, 0.07, 0.13)   # console name
    cards = bright(0.06, 0.94, 0.53, 0.74)    # card text and slider fills
    middle = bright(0.10, 0.90, 0.25, 0.45)   # empty: the game shows through here
    print(f"control center {w}x{h}: header {header:.3f} cards {cards:.3f} middle {middle:.3f}")
    assert header > 0.01, "the header text wasn't drawn (fonts?)"
    assert cards > 0.02, "the cards weren't drawn"
    assert middle < 0.001, "the middle of the screen should be left clear"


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
    if "--test-cc" in extra:
        check_control_center(extra[extra.index("--test-cc") + 1])
    w, h, px = read_ppm(out)
    left = avg(px, w, 0, w // 2 - 8, 0, h)
    right = avg(px, w, w // 2 + 8, w, 0, h)
    print(f"{codec}: {w}x{h} left={left} right={right}")
    assert left[0] > 180 and left[2] < 80, f"left half should be red: {left}"
    assert right[2] > 180 and right[0] < 80, f"right half should be blue: {right}"
    print("ENGINE SELF-TEST PASSED")


if __name__ == "__main__":
    main()
