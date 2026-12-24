"""Play a known test video through psrelay-engine and check the picture.

The video is red on the left half and blue on the right. The engine decodes it
(hardware if available, otherwise software), presents it with Vulkan, then
writes the last frame it rendered. This checks decode, colour conversion,
orientation and presenting, end to end. Exit code 0 = pass.
"""
import subprocess
import re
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

    def drawn(x0, x1, y0, y1):  # near-white text, or the light blue slider fills (CC_LIT, #8CC2FF)
        n = b = 0
        for y in range(int(y0 * h), int(y1 * h)):
            for x in range(int(x0 * w), int(x1 * w)):
                i = (y * w + x) * 3
                r, g, bl = px[i], px[i + 1], px[i + 2]
                n += 1
                b += (r > 200 and g > 200 and bl > 200) or (115 < r < 165 and 170 < g < 215 and bl > 225)
        return b / max(1, n)

    # Where things are: the 1920 x 1080 design, scaled to fit and centred
    # (as cc_layout.h does; the runner's window may be smaller than asked).
    sc = min(w / 1920, h / 1080)
    ox, oy = (w - 1920 * sc) / 2, (h - 1080 * sc) / 2

    def area(x0, x1, y0, y1, f=bright):
        return f((ox + x0 * sc) / w, (ox + x1 * sc) / w, (oy + y0 * sc) / h, (oy + y1 * sc) / h)

    header = area(96, 480, 48, 84)     # the game or console name
    cards = area(96, 1824, 685, 797, drawn)   # card text and slider fills
    # The band between the header and the lower half is left empty: the game shows through.
    live = area(96, 1824, 481, 665)    # the live tiles' words and numbers
    middle = area(96, 1824, 170, 360)  # empty: the game shows through here
    print(f"control center {w}x{h}: header {header:.3f} cards {cards:.3f} live {live:.3f} middle {middle:.3f}")
    # The picture itself, small and compressed, so it can be looked at from the log.
    import base64, zlib
    sw, sh = w // 2, h // 2
    small = bytearray()
    for y in range(sh):
        for x in range(sw):
            i = ((y * 2) * w + x * 2) * 3
            small += bytes(px[i:i + 3])
    blob = base64.b64encode(zlib.compress(f"P6\n{sw} {sh}\n255\n".encode() + bytes(small), 9)).decode()
    print("CC_PICTURE_BEGIN")
    for k in range(0, len(blob), 4000):
        print(blob[k:k + 4000])
    print("CC_PICTURE_END")
    assert header > 0.01, "the header text wasn't drawn (fonts?)"
    assert cards > 0.02, "the cards weren't drawn"
    assert live > 0.002, "the live tiles weren't drawn"
    assert middle < 0.001, "the band under the header should be left clear"


def main():
    engine, video, codec = sys.argv[1], sys.argv[2], sys.argv[3]
    extra = sys.argv[4:]  # e.g. --test-window 960x540 --upscale enhanced --pacing adaptive
    # --expect-blend (this script's own): the clip alternates black and white
    # frames, and with frame generation the dump is their in-between: grey.
    expect_blend = "--expect-blend" in extra
    extra = [a for a in extra if a != "--expect-blend"]
    out = Path("engine-test.ppm")
    out.unlink(missing_ok=True)
    p = subprocess.run([engine, "--test-file", video, "--test-codec", codec, "--test-frames", "10",
                        "--test-dump", str(out), *extra], capture_output=True, text=True, timeout=300)
    print(p.stdout)
    print(p.stderr[-4000:], file=sys.stderr)
    assert "READY" in p.stdout and "FIRST_FRAME" in p.stdout, "engine didn't render"
    assert "TEST_OK" in p.stdout, "engine didn't finish the test"
    # v1.71: the per-frame latency breakdown (engine/latency.h) reaches the log.
    assert "LATENCY n=" in p.stdout and " total=" in p.stdout, "no LATENCY line"
    if "--latency-csv" in extra:
        csv = Path(extra[extra.index("--latency-csv") + 1])
        rows = csv.read_text(encoding="utf-8").splitlines() if csv.exists() else []
        assert rows and rows[0].startswith("kind,t_s,net,"), "latency test CSV missing or without its header"
        assert sum(r.startswith("frame,") for r in rows) >= 5, f"latency test CSV has too few frames: {rows[:5]}"
        assert "latency test on" in p.stderr, "latency test mode didn't start"
    if "--upscale-to" in extra:
        # v1.51: never built taller than the window; a 2K/4K choice on a
        # smaller window upscales straight to the window and says so.
        assert "is larger than this window" in p.stderr, "2K/4K on a small window didn't fall back to the window's size"
        assert "picture built at" not in p.stderr, "the picture was built larger than the window"
    if "fsr" in extra:
        # libplacebo must accept and run the FSR 1.0 (RCAS) shader, not fall back.
        assert "FSR sharpening couldn't be set up" not in p.stderr, "FSR shader was rejected"
        assert "upscaling: FSR 1.0" in p.stderr, "FSR wasn't active at the first frame"
        assert "EASU): couldn't be set up" not in p.stderr, "FSR's upscaler (EASU) was rejected"
    if "--test-cc" in extra:
        check_control_center(extra[extra.index("--test-cc") + 1])
    if "--test-freeze-cc" in extra:
        # v2.22: the stream freezes after 3 frames; the Control Center opened
        # then must still be drawn (over the last picture).
        assert "Control Center drawn over the last picture" in p.stderr, "the menu wasn't drawn on the frozen picture"
        m = re.search(r"TEST_OK .*cc_redraws=(\d+)", p.stdout)
        assert m and int(m.group(1)) >= 1, "no redraw while frozen"
        check_control_center(extra[extra.index("--test-freeze-cc") + 1])
        print(f"frozen picture: Control Center drawn {m.group(1)} times")
        print("ENGINE SELF-TEST PASSED")
        return
    if "--frame-gen" in extra:
        # v1.94: an in-between picture after most frames (not the first, nor after a gap).
        assert "frame generation: on" in p.stderr, "frame generation didn't start"
        m = re.search(r"TEST_OK .*generated=(\d+)", p.stdout)
        assert m and int(m.group(1)) >= 5, f"too few in-between pictures: {m.group(0) if m else p.stdout[-300:]}"
        print(f"frame generation: {m.group(1)} in-between pictures for 10 frames")
    w, h, px = read_ppm(out)
    if expect_blend:
        grey = avg(px, w, 0, w, 0, h)
        print(f"{codec}: {w}x{h} in-between of a black and a white frame = {grey}")
        assert all(60 < c < 205 for c in grey), f"the in-between should be grey (a 50/50 blend): {grey}"
        print("ENGINE SELF-TEST PASSED")
        return
    left = avg(px, w, 0, w // 2 - 8, 0, h)
    right = avg(px, w, w // 2 + 8, w, 0, h)
    print(f"{codec}: {w}x{h} left={left} right={right}")
    # v2.35: behind the Control Center the picture is blurred (the red and blue
    # halves run into each other) and held down. Without the menu their edge stays sharp.
    edge = [avg(px, w, x, x + 1, 0, h) for x in (w // 2 - w // 100, w // 2 + w // 100)]
    print(f"beside the edge: {edge}")
    if "--test-cc" in extra:
        assert all(min(c[0], c[2]) > 20 for c in edge), "the game should be blurred behind the Control Center"
        # About 200; Vivid adds its 15% (229). Vivid twice, or HDR brightened again, clips at 255.
        assert 90 < left[0] < 240 and left[2] < 40, f"left half should be a dimmed red: {left}"
        assert 90 < right[2] < 240 and right[0] < 40, f"right half should be a dimmed blue: {right}"
        print("ENGINE SELF-TEST PASSED")
        return
    assert all(min(c[0], c[2]) < 20 for c in edge), "the game should be sharp without the Control Center"
    assert left[0] > 180 and left[2] < 80, f"left half should be red: {left}"
    assert right[2] > 180 and right[0] < 80, f"right half should be blue: {right}"
    print("ENGINE SELF-TEST PASSED")


if __name__ == "__main__":
    main()
