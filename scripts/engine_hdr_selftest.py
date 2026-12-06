"""HDR output self-test: play HDR10 test videos through psrelay-engine.

  python scripts/engine_hdr_selftest.py <engine> hdr.h265 hdr-untagged.h265 sdr.h265 expected.json

hdr.h265 is HDR10 (BT.2020, PQ, tagged, 1000-nit metadata); hdr-untagged.h265
is the same picture with no colour tags; both are Rec.709 red on the left and
blue on the right at 150 nits (scripts/make_hdr_test_video.py). Checks:
  1. HDR on an SDR screen is tone mapped: saturated red/blue, not washed out.
  2. As an HDR10 swapchain gets it (PQ, a 1000-nit screen), the picture's own
     PQ codes come through unchanged (nothing to tone map at 150 nits).
  3. An untagged 10-bit picture while HDR was asked of the PS5 is taken as
     HDR10 (else it shows washed out, as before).
  4. HDR output Off, or Windows HDR off: an SDR swapchain is asked for.
  5. An SDR stream never asks for HDR, even on an HDR screen.
CI's software Vulkan driver has no HDR swapchain, so what reaches a real HDR
screen is checked by drawing into an HDR10 texture instead (check 2).
"""
import json
import subprocess
import sys
from pathlib import Path


def read_ppm(path):
    data = Path(path).read_bytes()
    parts = data.split(b"\n", 3)
    w, h = map(int, parts[1].split())
    return w, h, parts[3]


def halves(path):
    w, h, px = read_ppm(path)
    out = []
    for x0, x1 in ((0, w // 2 - 8), (w // 2 + 8, w)):
        s, n = [0, 0, 0], 0
        for y in range(0, h, 4):
            for x in range(x0, x1, 4):
                i = (y * w + x) * 3
                for c in range(3):
                    s[c] += px[i + c]
                n += 1
        out.append([v / n for v in s])
    return out


def run(engine, video, *extra):
    out = Path("engine-hdr-test.ppm")
    out.unlink(missing_ok=True)
    p = subprocess.run([engine, "--test-file", video, "--test-codec", "h265", "--test-frames", "10",
                        "--test-dump", str(out), *extra], capture_output=True, text=True, timeout=300)
    print(" ".join(extra) or "(defaults)", "->", p.stdout.strip().replace("\n", " | "))
    hdr_lines = [ln for ln in p.stderr.splitlines() if "HDR" in ln or "screen " in ln]
    print("\n".join("   " + ln for ln in hdr_lines))
    assert "TEST_OK" in p.stdout, f"engine didn't finish: {p.stderr[-3000:]}"
    return halves(out), p.stderr


def saturated(name, left, right):
    print(f"   {name}: left {[round(v) for v in left]} right {[round(v) for v in right]}")
    assert left[0] > 180 and left[1] < 90 and left[2] < 90, f"{name}: left should be saturated red: {left}"
    assert right[2] > 180 and right[0] < 90 and right[1] < 90, f"{name}: right should be saturated blue: {right}"


def main():
    engine, hdr, untagged, sdr, expected = sys.argv[1:6]
    want = json.loads(Path(expected).read_text())

    # 1. SDR screen: tone mapped to SDR.
    (l, r), err = run(engine, hdr, "--test-display-hdr", "0")
    saturated("HDR on an SDR screen", l, r)
    assert "asking for an SDR swapchain, tone mapped" in err

    # 2. HDR screen (1000 nits), drawn as an HDR10 swapchain gets it.
    (l, r), err = run(engine, hdr, "--test-display-hdr", "1000", "--test-dump-hdr", "1000")
    print(f"   HDR10 out: left {[round(v) for v in l]} (want {want['left']}) right {[round(v) for v in r]} (want {want['right']})")
    for got, exp in ((l, want["left"]), (r, want["right"])):
        assert all(abs(g - e) <= 5 for g, e in zip(got, exp)), f"HDR10 picture changed on the way: {got} vs {exp}"
    assert "asking for an HDR10 swapchain" in err, "an HDR screen didn't get an HDR10 swapchain asked for"
    assert "HDR output: " in err

    # 3. Untagged 10-bit picture, HDR asked of the PS5: taken as HDR10.
    (l, r), err = run(engine, untagged, "--test-asked-hdr", "--test-display-hdr", "0")
    assert "taken as HDR10" in err, "an untagged HDR picture wasn't taken as HDR10"
    saturated("untagged HDR on an SDR screen", l, r)
    (l, r), err = run(engine, untagged, "--test-asked-hdr", "--test-display-hdr", "1000", "--test-dump-hdr", "1000")
    for got, exp in ((l, want["left"]), (r, want["right"])):
        assert all(abs(g - e) <= 5 for g, e in zip(got, exp)), f"untagged HDR10 picture changed: {got} vs {exp}"

    # 4. HDR output Off on an HDR screen: SDR, tone mapped.
    (l, r), err = run(engine, hdr, "--hdr", "off", "--test-display-hdr", "1000")
    saturated("HDR output Off", l, r)
    assert "asking for an SDR swapchain, tone mapped" in err and "asking for an HDR10" not in err

    # 5. SDR stream on an HDR screen: untouched, no HDR at all.
    (l, r), err = run(engine, sdr, "--test-display-hdr", "1000")
    assert "HDR picture" not in err and "taken as HDR10" not in err, "an SDR stream was treated as HDR"
    assert l[0] > 180 and l[2] < 80 and r[2] > 180 and r[0] < 80, f"SDR picture changed: {l} {r}"
    print("ENGINE HDR SELF-TEST PASSED")


if __name__ == "__main__":
    main()
