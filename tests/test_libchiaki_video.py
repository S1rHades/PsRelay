"""libchiaki video fixes from scripts/patch_libchiaki.py (patch_video), checked
against the real chiaki-ng v1.10.1 source (CHIAKI_SRC or build/chiaki-ng-src).
Skipped when the source or gcc is missing."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _src():
    for c in (os.environ.get("CHIAKI_SRC"), ROOT / "build" / "chiaki-ng-src"):
        if c and (Path(c) / "lib" / "src" / "videoreceiver.c").exists():
            return Path(c)
    return None


def _patcher():
    spec = importlib.util.spec_from_file_location("plc_video", ROOT / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, ["x"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    return m


@pytest.fixture
def patched(tmp_path):
    src = _src()
    if src is None or shutil.which("gcc") is None:
        pytest.skip("no chiaki-ng source or gcc")
    shutil.copytree(src / "lib", tmp_path / "lib")
    m = _patcher()
    # Same order as the build: patch_lost touches videoreceiver.c first.
    for name in ("patch_audio", "patch_quality", "patch_packetstats", "patch", "patch_session",
                 "patch_takion", "patch_upnp", "patch_lost", "patch_video"):
        fn = getattr(m, name, None)
        if fn is not None:
            try:
                fn(tmp_path)
            except FileNotFoundError:
                pass  # a patch for a file outside lib/ (not copied here)
    return tmp_path, m


def _run_c(tmp_path, name, code, *sources):
    c = tmp_path / f"{name}.c"
    c.write_text(code, encoding="utf-8")
    exe = tmp_path / name
    subprocess.run(["gcc", "-O1", "-w", f"-I{tmp_path}/lib/include", str(c), *map(str, sources), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_patch_video_applies_to_the_real_source_and_is_idempotent(patched):
    root, m = patched
    v = (root / "lib" / "src" / "videoreceiver.c").read_text(encoding="utf-8")
    assert v.count("psrelay_unreported(&psrelay_start") == 2
    assert "psrelay_overflow_cb" in (root / "lib" / "src" / "reorderqueue.c").read_text(encoding="utf-8")
    assert "takion_av_overflow;" in (root / "lib" / "src" / "takion.c").read_text(encoding="utf-8")
    assert "chiaki_mutex_lock(&stats->mutex); /* PSRelay" in (root / "lib" / "src" / "packetstats.c").read_text(encoding="utf-8")
    m.patch_video(root)  # second run changes nothing
    assert (root / "lib" / "src" / "videoreceiver.c").read_text(encoding="utf-8") == v


CORRUPT_MAIN = r"""
#include <stdio.h>
#include <chiaki/seqnum.h>
%s
int main(void)
{
  ChiakiSeqNum16 s;
  int ok = 1;
  s = 10; ok &= psrelay_unreported(&s, 12) && s == 10;     /* first report: all of it */
  s = 10; ok &= psrelay_unreported(&s, 15) && s == 13;     /* same start again: only 13..15 */
  s = 10; ok &= !psrelay_unreported(&s, 15);               /* nothing new: not sent */
  s = 12; ok &= !psrelay_unreported(&s, 14);               /* inside what was sent */
  s = 40; ok &= psrelay_unreported(&s, 41) && s == 40;     /* a later, separate loss */
  /* ~10 min clean at 60 fps (36000 frames: past half the 16-bit range): still sent */
  s = 36041; ok &= psrelay_unreported(&s, 36042) && s == 36041;
  s = 65530; ok &= psrelay_unreported(&s, 65535) && s == 65530;
  s = 65530; ok &= psrelay_unreported(&s, 3) && s == 0;    /* across the 16-bit wrap */
  s = 2; ok &= !psrelay_unreported(&s, 3);
  printf("%%s\n", ok ? "OK" : "WRONG");
  return ok ? 0 : 1;
}
"""


def test_corrupt_frames_are_reported_to_the_ps5_once(patched, tmp_path):
    _, m = patched
    helper = m.VREC_HELPER_NEW[len(m.VREC_HELPER_OLD):]
    _run_c(tmp_path, "corrupt", CORRUPT_MAIN % helper)


REORDER_MAIN = r"""
#include <stdio.h>
#include <stdlib.h>
#include <chiaki/reorderqueue.h>
static int over[64], n_over, dropped[64], n_drop;
static void on_over(uint64_t seq, void *e, void *u) { over[n_over++] = (int)seq; free(e); }
static void on_drop(uint64_t seq, void *e, void *u) { dropped[n_drop++] = (int)seq; free(e); }
static void *mk(void) { return malloc(1); }
int main(void)
{
  ChiakiReorderQueue q;
  if(chiaki_reorder_queue_init_16(&q, 3, 0) != CHIAKI_ERR_SUCCESS) return 1;  /* 8 slots */
  chiaki_reorder_queue_set_drop_strategy(&q, CHIAKI_REORDER_QUEUE_DROP_STRATEGY_BEGIN);
  chiaki_reorder_queue_set_drop_cb(&q, on_drop, NULL);
  q.psrelay_overflow_cb = on_over;
  /* Packet 0 is lost; 1..10 arrive and wait behind it until the queue overflows. */
  for(int i = 1; i <= 10; i++) chiaki_reorder_queue_push(&q, i, mk());
  /* Pushed out by overflow: 0 (never arrived: nothing to hand on), then 1, 2. */
  int ok = n_over == 2 && over[0] == 1 && over[1] == 2 && n_drop == 0;
  /* The rest come out in order after them. */
  uint64_t seq; void *e; int next = 3;
  while(chiaki_reorder_queue_pull(&q, &seq, &e)) { ok &= (int)seq == next++; free(e); }
  ok &= next == 11;
  /* A duplicate or too-old packet is still dropped, not handed on. */
  chiaki_reorder_queue_push(&q, 5, mk());
  ok &= n_drop == 1 && n_over == 2;
  chiaki_reorder_queue_fini(&q);
  printf("%s\n", ok ? "OK" : "WRONG");
  return ok ? 0 : 1;
}
"""


def test_video_packets_pushed_out_of_a_full_queue_are_handed_on_in_order(patched, tmp_path):
    root, _ = patched
    _run_c(tmp_path, "reorder", REORDER_MAIN, root / "lib" / "src" / "reorderqueue.c")
