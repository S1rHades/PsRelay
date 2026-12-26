"""Detail boost (v2.55): plays a soft, low-contrast texture through the engine
with it off and on, and checks that on shows clearly more contrast. A shader
the graphics driver rejects would otherwise go unseen: libplacebo drops it and
still draws the picture.

    python scripts/engine_detail_selftest.py <engine.exe> <soft.h265>
"""
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from engine_selftest import read_ppm  # noqa: E402


def contrast(engine, video, detail, level):
    out = Path(f"detail-{detail}.ppm")
    out.unlink(missing_ok=True)
    p = subprocess.run([engine, "--test-file", video, "--test-codec", "h265", "--test-frames", "10",
                        "--test-dump", str(out), "--upscale", "fsr", "--detail", detail],
                       capture_output=True, text=True, timeout=300)
    assert "TEST_OK" in p.stdout, p.stdout + p.stderr[-2000:]
    assert f"detail boost {level}" in p.stderr, f"{detail} wasn't used: {p.stderr[-2000:]}"
    assert "Failed executing hook" not in p.stderr, "the sharpening shader was rejected"
    return statistics.pstdev(read_ppm(out)[2][1::3])  # green


def main():
    engine, video = sys.argv[1], sys.argv[2]
    off, light, strong = (contrast(engine, video, d, n) for d, n in (("off", "0.0"), ("light", "0.6"), ("strong", "1.2")))
    print(f"contrast: off {off:.2f}, light {light:.2f}, strong {strong:.2f}")
    assert off * 1.15 < light and light * 1.15 < strong, "Detail boost didn't lift the texture"
    print("DETAIL BOOST SELF-TEST PASSED")


if __name__ == "__main__":
    main()
