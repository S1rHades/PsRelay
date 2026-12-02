"""The engine's audio catch-up resampler, compiled on its own from the engine
source (it's plain C between the AUDIO_SHRINK markers)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_audio_drift_resampler_is_exact_at_1x_and_smooth_at_0_3_percent(tmp_path):
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    part = re.search(r"// AUDIO_SHRINK_BEGIN.*?// AUDIO_SHRINK_END", src, re.S).group(0)
    main = (ROOT / "tests" / "audio_shrink_main.c").read_text(encoding="utf-8")
    c = tmp_path / "t.c"
    c.write_text("#include <stdint.h>\n#include <stddef.h>\n#include <stdio.h>\n#include <stdbool.h>\n#include <math.h>\n" + part + "\n" + main)
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-o", str(exe), str(c), "-lm"], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
