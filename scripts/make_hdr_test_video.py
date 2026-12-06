"""Raw frames for the HDR self-test: an HDR10 picture (BT.2020, PQ) that is
Rec.709 red on the left half and Rec.709 blue on the right, at 150 nits.

  python scripts/make_hdr_test_video.py out.yuv expected.json

out.yuv is 640x360 yuv420p10le, 30 frames (limited range, BT.2020 non-constant
luminance), for ffmpeg/x265 to encode with or without HDR10 tags.
expected.json holds each half's PQ-coded R'G'B' (0..255): what an HDR10
swapchain must receive when nothing needs tone mapping.
"""
import json
import struct
import sys

W, H, FRAMES, NITS = 640, 360, 30, 150.0
M1, M2 = 2610 / 16384, 2523 / 4096 * 128
C1, C2, C3 = 3424 / 4096, 2413 / 4096 * 32, 2392 / 4096 * 32
BT709_TO_2020 = ((0.6274, 0.3293, 0.0433), (0.0691, 0.9195, 0.0114), (0.0164, 0.0880, 0.8956))


def pq(nits):
    y = max(0.0, nits / 10000.0) ** M1
    return ((C1 + C2 * y) / (1 + C3 * y)) ** M2


def coded(rgb709):
    lin = [sum(BT709_TO_2020[r][c] * rgb709[c] for c in range(3)) * NITS for r in range(3)]
    return [pq(v) for v in lin]


def ycbcr10(rgbp):
    r, g, b = rgbp
    y = 0.2627 * r + 0.6780 * g + 0.0593 * b
    cb, cr = (b - y) / 1.8814, (r - y) / 1.4746
    q = lambda v, lo, span: max(0, min(1023, round(lo + span * v)))
    return q(y, 64, 876), q(cb, 512, 896), q(cr, 512, 896)


def main():
    out, expected = sys.argv[1], sys.argv[2]
    red, blue = coded((1, 0, 0)), coded((0, 0, 1))
    (yl, ul, vl), (yr, ur, vr) = ycbcr10(red), ycbcr10(blue)
    row_y = struct.pack("<H", yl) * (W // 2) + struct.pack("<H", yr) * (W // 2)
    row_u = struct.pack("<H", ul) * (W // 4) + struct.pack("<H", ur) * (W // 4)
    row_v = struct.pack("<H", vl) * (W // 4) + struct.pack("<H", vr) * (W // 4)
    frame = row_y * H + row_u * (H // 2) + row_v * (H // 2)
    with open(out, "wb") as f:
        for _ in range(FRAMES):
            f.write(frame)
    with open(expected, "w") as f:
        json.dump({"left": [round(v * 255, 1) for v in red], "right": [round(v * 255, 1) for v in blue]}, f)
    print(f"HDR test picture: left R'G'B' {[round(v * 255) for v in red]}, right {[round(v * 255) for v in blue]}")


if __name__ == "__main__":
    main()
