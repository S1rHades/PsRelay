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
  ok &= audio_cushion_ms(&a, 0) == 80.0;                 /* starts at 80 ms (bumpy start) */
  ok &= audio_cushion_ms(&a, 59000) == 80.0;             /* held for the first minute */
  ok &= audio_cushion_ms(&a, 60000) == 70.0;             /* then eases toward 40 */
  audio_cushion_dropout(&a, 61000); ok &= a.target == 90.0;   /* +20 per dropout */
  audio_cushion_dropout(&a, 62000); ok &= a.target == 100.0;
  audio_cushion_dropout(&a, 63000); ok &= a.target == 100.0; /* capped */
  ok &= audio_cushion_ms(&a, 122000) == 100.0;           /* not yet a quiet minute */
  ok &= audio_cushion_ms(&a, 123000) == 90.0;            /* a quiet minute: -10 */
  ok &= audio_cushion_ms(&a, 124000) == 90.0;            /* at most 10 a minute */
  double t = 123000; for(int i = 0; i < 10; i++){ t += 60000; audio_cushion_ms(&a, t); }
  ok &= a.target == 40.0;                                /* back to 40, never below */
  audio_cushion_gap(&a, 97.0, t);                        /* a 97 ms pause in delivery */
  ok &= fabs(audio_cushion_ms(&a, t + 1) - 58.2) < 0.01; /* floor 60% of it, at once */
  t += 120000 + 60000; audio_cushion_gap(&a, 20.0, t);   /* 2 min later only short pauses */
  for(int i = 0; i < 4; i++){ t += 60000; audio_cushion_ms(&a, t); }
  ok &= a.target == 40.0;                                /* eases back to 40 */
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
