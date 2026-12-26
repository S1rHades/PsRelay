"""Clarity (v2.55): plays a clip with soft texture on the left and faint specks
between dark stripes on the right through the engine with it off and on, and checks
that on lifts the texture and smooths the specks. A shader the graphics driver
rejects would otherwise go unseen: libplacebo drops it and still draws.

    python scripts/engine_clarity_selftest.py <engine.exe> <soft.h265>
"""
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from engine_selftest import read_ppm  # noqa: E402


def contrast(engine, video, on):
    state = "on" if on else "off"
    out = Path(f"clarity-{state}.ppm")
    out.unlink(missing_ok=True)
    p = subprocess.run([engine, "--test-file", video, "--test-codec", "h265", "--test-frames", "10",
                        "--test-dump", str(out), "--upscale", "fsr", *(["--clarity"] if on else [])],
                       capture_output=True, text=True, timeout=300)
    assert "TEST_OK" in p.stdout, p.stdout + p.stderr[-2000:]
    assert f"Clarity {state}" in p.stderr, f"Clarity {state} wasn't used: {p.stderr[-2000:]}"
    assert "Failed executing hook" not in p.stderr, "the shader was rejected"
    w, h, px = read_ppm(out)

    assert w == 1280, f"the test window is {w} wide, not 1280"

    def spread(columns):  # of green, in the middle rows
        return statistics.pstdev(px[(y * w + x) * 3 + 1] for y in range(h // 4, h * 3 // 4) for x in columns)
    return spread(range(128, 512)), spread([x for x in range(704, 1216) if 24 <= x % 64 < 48])


def main():
    engine, video = sys.argv[1], sys.argv[2]
    (tex_off, spk_off), (tex_on, spk_on) = (contrast(engine, video, on) for on in (False, True))
    print(f"texture: off {tex_off:.2f}, on {tex_on:.2f}; specks: off {spk_off:.2f}, on {spk_on:.2f}")
    assert tex_on > tex_off * 1.3, "Clarity didn't lift the texture"
    assert spk_on < spk_off * 0.8, "Clarity didn't smooth the specks"
    print("CLARITY SELF-TEST PASSED")


if __name__ == "__main__":
    main()
