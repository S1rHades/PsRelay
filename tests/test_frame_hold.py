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
  double t = 10000, ask_at[2] = {0, 0};
  /* 3 s of damaged frames at 60 fps over PSN (rtt 150 ms), Smart (cap 100 ms
     since v1.84), packets no longer being lost. */
  for(int i = 0; i < 180; i++, t += F)
  {
    bool hide = hold_decide(&h, true, false, t, F, HOLD_CAP_SMART, 150.0, 0.0, &ask);
    if(hide) hidden++; else shown++;
    if(ask) { if(asks < 2) ask_at[asks] = t - 10000; asks++; }
  }
  /* Held for the cap (6 frames: 0..83 ms), then shown: no fresh holds (the
     old slideshow hid ~14 of every 15 frames for the whole 2 s). v1.84: the
     cap was 250 ms (15 frames); 7 Dec it froze 765 frames in 27 minutes. */
  if(hidden < 6 || hidden > 7) return fail("hidden during the first cap only");
  if(shown != 180 - hidden) return fail("past the cap, damaged frames show");
  /* A keyframe asked for once damage outlasted the round trip + 150 ms (v1.84;
     the PS5 heals a short smear itself within about a round trip), and again
     2.5 s later since damage still lasts (v1.72: 1 s before). */
  if(asks != 2) return fail("two keyframe requests in 3 s");
  if(ask_at[0] < 300 || ask_at[0] > 300 + F + 0.01) return fail("asked at the round trip + 150 ms");
  if(ask_at[1] - ask_at[0] < 2500 || ask_at[1] - ask_at[0] > 2500 + F + 0.01) return fail("retried 2.5 s after the first ask");

  /* A clean frame ends the episode; new damage starts a new hold. */
  if(hold_decide(&h, false, false, t, F, 250.0, 150.0, 0.0, &ask)) return fail("clean frame shown");
  t += F;
  if(!hold_decide(&h, true, false, t, F, 250.0, 150.0, 0.0, &ask)) return fail("new damage held again");

  /* A keyframe ends a hold at once and is shown. */
  t += F;
  if(hold_decide(&h, true, true, t, F, 250.0, 150.0, 0.0, &ask) || h.holding) return fail("keyframe shown");

  /* While packets are still being lost: no keyframe request before 700 ms
     (v1.84; was 1 s), then one. */
  FrameHold g = {0};
  int asks_loss = 0;
  double loss_at = -1;
  t = 50000;
  for(int i = 0; i < 60; i++, t += F)
  {
    hold_decide(&g, true, false, t, F, HOLD_CAP_SMART, 150.0, t - 100.0, &ask);
    if(ask && loss_at < 0) loss_at = t - 50000;
    asks_loss += ask;
  }
  if(asks_loss != 1 || loss_at < 700 || loss_at > 700 + F + 0.01) return fail("mid-loss: the first request 700 ms in");

  /* Sustained loss (a 10-20% burst: a new loss every ~100 ms) for 12 s, damage
     never clearing: the picture shows past the cap and keyframes keep being
     asked for 700 ms in (v1.84; 1 s before), 2.5 s later, then every 3 s
     (v1.72; v1.68 never asked). */
  {
    FrameHold b = {0};
    double gaps[] = {700, 2500, 3000, 3000, 3000, 3000, 3000, 3000}; /* first: into the damage */
    int n = 0, shown_b = 0;
    double prev = 0;
    double t0 = 200000;
    t = t0;
    for(int i = 0; i < 12 * 60; i++, t += F)
    {
      double loss = t0 + (i / 6) * 100.0; /* last loss: within 100 ms */
      if(!hold_decide(&b, true, false, t, F, HOLD_CAP_SMART, 90.0, loss, &ask)) shown_b++;
      if(ask)
      {
        if(n >= 8) return fail("too many asks in a sustained burst");
        double d = (t - t0) - prev - gaps[n];
        prev = t - t0;
        if(d < 0 || d > F + 0.01) { printf("ask %d at %.0f ms\n", n, t - t0); return fail("ask timing with backoff"); }
        n++;
      }
    }
    if(n != 4) return fail("keeps asking through a 12 s burst");
    if(shown_b < 12 * 60 - 7) return fail("past the cap, a sustained burst shows its frames");

    /* The keyframe arrives: shown, backoff reset. Loss starts again at once:
       first ask 700 ms into the new damage, then 2.5 s later again (not 3 s). */
    if(hold_decide(&b, false, true, t, F, 250.0, 90.0, t, &ask) || ask) return fail("keyframe ends the burst");
    t += F;
    double t1 = t, first = -1, second = -1;
    for(int i = 0; i < 4 * 60; i++, t += F)
    {
      hold_decide(&b, true, false, t, F, 250.0, 90.0, t - 50.0, &ask);
      if(ask) { if(first < 0) first = t - t1; else if(second < 0) second = t - t1; }
    }
    if(first < 700 || first > 700 + F + 0.01) return fail("new burst: first ask after 700 ms");
    if(second - first < 2500 || second - first > 2500 + F + 0.01) return fail("backoff reset by the keyframe");
  }

  /* A clean frame now and then: asks stay >= 1 s apart and keep coming. */
  {
    FrameHold c = {0};
    int n = 0;
    double last = -1e9, t0 = 400000;
    t = t0;
    for(int i = 0; i < 6 * 60; i++, t += F)
    {
      bool clean = (i % 90) == 89;
      hold_decide(&c, !clean, false, t, F, 250.0, 90.0, 0.0, &ask);
      if(ask) { if(t - last < 2500) return fail("asks at least 2.5 s apart"); last = t; n++; }
    }
    if(n < 3) return fail("each damage episode past its ask time asks");
  }

  /* On-and-off damage (6 Dec 14:17, PSN, 30 fps): a loss every ~170 ms, 3
     damaged frames then 2 clean ones, for 5 s. Each clean frame ended the
     episode, so v1.70 never asked. One stretch now: first ask 1 s in, then
     2.5 s later (v1.72). */
  {
    FrameHold o = {0};
    const double F30 = 1000.0 / 30.0;
    double t0 = 600000, first = -1, prev = -1, loss = 0;
    int n = 0;
    t = t0;
    for(int i = 0; i < 5 * 30; i++, t += F30)
    {
      bool dmg = (i % 5) < 3;
      if(i % 5 == 0) loss = t;
      hold_decide(&o, dmg, false, t, F30, 250.0, 92.0, loss, &ask);
      if(ask)
      {
        if(prev >= 0 && t - prev < 1000) return fail("on-and-off: asks at least 1 s apart");
        if(first < 0) first = t - t0;
        prev = t;
        n++;
      }
    }
    if(first < 1000 || first > 1000 + 5 * F30) { printf("first at %.0f\n", first); return fail("on-and-off damage: first ask about 1 s in"); }
    if(n < 2) return fail("on-and-off damage keeps asking");
    /* A clean second ends the stretch: new on-and-off damage waits 1 s again. */
    for(int i = 0; i < 40; i++, t += F30)
      hold_decide(&o, false, false, t, F30, 250.0, 92.0, loss, &ask);
    double t2 = t;
    first = -1;
    for(int i = 0; i < 2 * 30; i++, t += F30)
    {
      if(i % 5 == 0) loss = t;
      hold_decide(&o, (i % 5) < 3, false, t, F30, 250.0, 92.0, loss, &ask);
      if(ask && first < 0) first = t - t2;
    }
    if(first < 1000 || first > 1000 + 5 * F30) return fail("after a clean second, a new stretch waits 1 s");
  }

  /* Strong (cap 250 since v1.84): asks at round trip + 150 = 300 ms. */
  FrameHold s = {0};
  double at = -1;
  t = 90000;
  for(int i = 0; i < 40; i++, t += F)
  {
    hold_decide(&s, true, false, t, F, HOLD_CAP_STRONG, 150.0, 0.0, &ask);
    if(ask && at < 0) at = t - 90000;
  }
  if(at < 300 || at > 300 + F) return fail("Strong asks at rtt + 150");

  /* A home network (rtt 5 ms) on Smart asks 155 ms in, just past the cap. */
  FrameHold l = {0};
  at = -1;
  t = 120000;
  for(int i = 0; i < 20; i++, t += F)
  {
    hold_decide(&l, true, false, t, F, HOLD_CAP_SMART, 5.0, 0.0, &ask);
    if(ask && at < 0) at = t - 120000;
  }
  if(at < 155 || at > 155 + F + 0.01) return fail("LAN asks at rtt + 150");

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
