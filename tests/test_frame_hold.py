"""Smart frame recovery's per-frame decision (hold_decide), compiled on its own
from the engine source (plain C between the HOLD_DECIDE markers)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

MAIN = r"""
#define F (1000.0 / 60.0)
static int fail(const char *what) { printf("WRONG: %s\n", what); return 1; }

int main(void)
{
  FrameHold h = {0};
  bool ask;
  int hidden = 0, shown = 0, asks = 0;
  double t = 10000, ask_at = 0;
  /* 2 s of damaged frames at 60 fps over PSN (rtt 150 ms), Smart (cap 250 ms),
     packets no longer being lost. */
  for(int i = 0; i < 120; i++, t += F)
  {
    bool hide = hold_decide(&h, true, false, t, F, 250.0, 150.0, 0.0, &ask);
    if(hide) hidden++; else shown++;
    if(ask) { asks++; ask_at = t - 10000; }
  }
  /* Held for the cap (15 frames: 0..233 ms), then shown: no fresh holds (the
     old slideshow hid ~14 of every 15 frames for the whole 2 s). */
  if(hidden < 15 || hidden > 16) return fail("hidden during the first cap only");
  if(shown != 120 - hidden) return fail("past the cap, damaged frames show");
  /* A keyframe asked for before the cap ended the hold, and (v1.69) again
     once the damage has lasted 1.5 s past that request. */
  if(asks != 2) return fail("two keyframe requests in 2 s");
  if(ask_at < 1730 || ask_at > 1770) return fail("asked again 1.5 s later");

  /* A clean frame ends the episode; new damage starts a new hold. */
  if(hold_decide(&h, false, false, t, F, 250.0, 150.0, 0.0, &ask)) return fail("clean frame shown");
  t += F;
  if(!hold_decide(&h, true, false, t, F, 250.0, 150.0, 0.0, &ask)) return fail("new damage held again");

  /* A keyframe ends a hold at once and is shown. */
  t += F;
  if(hold_decide(&h, true, true, t, F, 250.0, 150.0, 0.0, &ask) || h.holding) return fail("keyframe shown");

  /* While packets are still being lost: no keyframe request. */
  FrameHold g = {0};
  int asks_loss = 0;
  t = 50000;
  for(int i = 0; i < 60; i++, t += F)
  {
    hold_decide(&g, true, false, t, F, 250.0, 150.0, t - 100.0, &ask);
    asks_loss += ask;
  }
  if(asks_loss) return fail("no request in the first second mid-loss");
  /* v1.69: but a loss burst that goes on asks every 1.5 s from 1.5 s in. */
  for(int i = 60; i < 240; i++, t += F)
  {
    hold_decide(&g, true, false, t, F, 250.0, 150.0, t - 100.0, &ask);
    asks_loss += ask;
  }
  if(asks_loss != 2) return fail("lasting loss asks at 1.5 s and 3 s");

  /* Strong (cap 500): asks at round trip + 250 = 400 ms, inside the hold. */
  FrameHold s = {0};
  double at = -1;
  t = 90000;
  for(int i = 0; i < 40; i++, t += F)
  {
    hold_decide(&s, true, false, t, F, 500.0, 150.0, 0.0, &ask);
    if(ask && at < 0) at = t - 90000;
  }
  if(at < 400 || at > 400 + F) return fail("Strong asks at rtt + 250");

  /* A home network (rtt 5 ms) on Smart asks inside the cap as before. */
  FrameHold l = {0};
  at = -1;
  t = 120000;
  for(int i = 0; i < 20; i++, t += F)
  {
    hold_decide(&l, true, false, t, F, 250.0, 5.0, 0.0, &ask);
    if(ask && at < 0) at = t - 120000;
  }
  if(at < 230 || at > 250) return fail("LAN asks before the cap");

  printf("OK\n");
  return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_damage_is_held_once_per_episode_and_a_keyframe_is_asked_for_on_psn(tmp_path):
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    part = re.search(r"// HOLD_DECIDE_BEGIN.*?// HOLD_DECIDE_END", src, re.S).group(0)
    c = tmp_path / "t.c"
    c.write_text("#include <stdio.h>\n#include <stdbool.h>\n" + part + "\n" + MAIN, encoding="utf-8")
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c), "-lm"], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
