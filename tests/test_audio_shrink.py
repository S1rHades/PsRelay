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
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c), "-lm"], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


CUSHION_MAIN = r"""
int main(void){
  int ok = 1;
  AudioCushion a = {0};
  ok &= audio_cushion_ms(&a, 0) == 40.0;                 /* starts at 40 ms */
  audio_cushion_dropout(&a, 1000); ok &= a.target == 60.0;
  audio_cushion_dropout(&a, 2000); ok &= a.target == 80.0;
  audio_cushion_dropout(&a, 3000); audio_cushion_dropout(&a, 4000);
  ok &= a.target == 100.0;                               /* capped */
  ok &= audio_cushion_ms(&a, 30000) == 100.0;            /* not yet a quiet minute */
  ok &= audio_cushion_ms(&a, 64000) == 90.0;             /* a quiet minute: -10 */
  ok &= audio_cushion_ms(&a, 65000) == 90.0;             /* at most 10 a minute */
  double t = 64000; for(int i = 0; i < 10; i++){ t += 60000; audio_cushion_ms(&a, t); }
  ok &= a.target == 40.0;                                /* back to 40, never below */
  int16_t b[2*480]; for(int i = 0; i < 2*480; i++) b[i] = 10000;
  audio_fade_in(b, 480, 2, 240);
  ok &= b[0] == 0 && b[1] == 0 && b[2*120] > 4000 && b[2*120] < 6000 && b[2*300] == 10000;
  printf("%s\n", ok ? "OK" : "WRONG");
  return ok ? 0 : 1;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_audio_cushion_grows_after_dropouts_and_eases_back(tmp_path):
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    part = re.search(r"// AUDIO_SHRINK_BEGIN.*?// AUDIO_SHRINK_END", src, re.S).group(0)
    c = tmp_path / "c.c"
    c.write_text("#include <stdint.h>\n#include <stddef.h>\n#include <stdio.h>\n#include <stdbool.h>\n#include <math.h>\n" + part + "\n" + CUSHION_MAIN)
    exe = tmp_path / "c"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c), "-lm"], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
