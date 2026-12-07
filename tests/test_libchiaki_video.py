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
                 "patch_takion", "patch_upnp", "patch_lost", "patch_decoder", "patch_video", "patch_net",
                 "patch_rtt", "patch_psn_wait", "patch_congestion", "patch_frames_seen", "patch_silence"):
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


def test_patch_net_applies_to_the_real_source_and_is_idempotent(patched):
    root, m = patched
    t = (root / "lib" / "src" / "takion.c").read_text(encoding="utf-8")
    assert t.count("psrelay_gap_since(queue, now)") == 2  # v1.61: v1.59's timing again
    assert "psrelay_late_cb = takion_av_late" in t and "psrelay_video_late++" in t
    assert "psrelay_video_late" in (root / "lib" / "include" / "chiaki" / "takion.h").read_text(encoding="utf-8")
    assert "a resend of one we have" in t
    m.patch_net(root)
    assert (root / "lib" / "src" / "takion.c").read_text(encoding="utf-8") == t



def test_a_blacked_out_route_does_not_end_the_session(patched):
    # 6 Dec 15:47 path test: the route to the PS5 went silent for 7-16 s about
    # every minute. A router's "unreachable" answer made Takion's recv() fail
    # and end the session; the PSN control channel gave up after 10 s.
    root, m = patched
    t = (root / "lib" / "src" / "takion.c").read_text(encoding="utf-8")
    assert t.count("psrelay_net_unreachable") == 2 and "return CHIAKI_ERR_TIMEOUT;\n\t\t}\n\t}" in t
    assert t.index("static bool psrelay_net_unreachable") < t.index("received_sz = recv(takion->sock")
    c = (root / "lib" / "src" / "ctrl.c").read_text(encoding="utf-8")
    assert "#define CTRL_RUDP_ERROR_LIMIT_MS 30000" in c
    m.patch_silence(root)
    assert (root / "lib" / "src" / "takion.c").read_text(encoding="utf-8") == t
    subprocess.run(["gcc", "-fsyntax-only", "-w", f"-I{root}/lib/include", f"-I{root}/lib/src",
                    str(root / "lib" / "src" / "takion.c")], check=True)


FRAME_MAIN = r"""
#include <stdio.h>
#include <string.h>
#include <chiaki/frameprocessor.h>
#include <chiaki/packetstats.h>
#include <chiaki/fec.h>
ChiakiErrorCode chiaki_fec_decode(uint8_t *b, size_t u, size_t s, unsigned int k, unsigned int m, const unsigned int *e, size_t n) { return CHIAKI_ERR_UNKNOWN; }
static uint8_t data[64];
static ChiakiTakionAVPacket pkt(int unit, int total, int fec)
{
  ChiakiTakionAVPacket p; memset(&p, 0, sizeof(p));
  p.is_video = true; p.unit_index = unit; p.units_in_frame_total = total; p.units_in_frame_fec = fec;
  p.data = data; p.data_size = sizeof(data);
  return p;
}
int main(void)
{
  ChiakiLog log; chiaki_log_init(&log, 0, NULL, NULL);
  ChiakiFrameProcessor fp; chiaki_frame_processor_init(&fp, &log);
  ChiakiPacketStats st; chiaki_packet_stats_init(&st);
  uint64_t rx, lost; int ok = 1;
  /* A frame of 5 units with no error-correction units, all of them arriving. */
  ChiakiTakionAVPacket p = pkt(0, 5, 0);
  ok &= chiaki_frame_processor_alloc_frame(&fp, &p) == CHIAKI_ERR_SUCCESS;
  for(int i = 0; i < 5; i++) { p = pkt(i, 5, 0); chiaki_frame_processor_put_unit(&fp, &p); }
  chiaki_frame_processor_report_packet_stats(&fp, &st);
  chiaki_packet_stats_get(&st, true, &rx, &lost);
  ok &= rx == 5 && lost == 0;               /* stock libchiaki: lost == 1 */
  /* 6 source + 2 error-correction units, one source unit missing: 1 lost. */
  p = pkt(0, 8, 2);
  ok &= chiaki_frame_processor_alloc_frame(&fp, &p) == CHIAKI_ERR_SUCCESS;
  for(int i = 0; i < 8; i++) if(i != 3) { p = pkt(i, 8, 2); chiaki_frame_processor_put_unit(&fp, &p); }
  chiaki_frame_processor_report_packet_stats(&fp, &st);
  chiaki_packet_stats_get(&st, true, &rx, &lost);
  ok &= rx == 7 && lost == 1;
  printf("%s rx=%llu lost=%llu\n", ok ? "OK" : "WRONG", (unsigned long long)rx, (unsigned long long)lost);
  return ok ? 0 : 1;
}
"""


def test_a_frame_with_no_error_correction_units_reports_no_phantom_loss(patched, tmp_path):
    root, _ = patched
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "jerasure.h").write_text("")
    (stub / "cauchy.h").write_text("")
    c = tmp_path / "fp.c"
    c.write_text(FRAME_MAIN, encoding="utf-8")
    exe = tmp_path / "fp"
    src = root / "lib" / "src"
    r = subprocess.run(["gcc", "-O1", "-w", "-fpermissive", f"-I{stub}", f"-I{root}/lib/include", str(c),
                        str(src / "frameprocessor.c"), str(src / "packetstats.c"), str(src / "log.c"),
                        str(src / "thread.c"), "-lpthread", "-o", str(exe)], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("frame processor does not build alone here: " + r.stderr[-300:])
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


LATE_MAIN = r"""
#include <stdio.h>
#include <stdlib.h>
#include <chiaki/reorderqueue.h>
static int late[8], n_late, n_drop;
static void on_late(uint64_t seq, void *e, void *u) { late[n_late++] = (int)seq; free(e); }
static void on_drop(uint64_t seq, void *e, void *u) { n_drop++; free(e); }
int main(void)
{
  ChiakiReorderQueue q;
  chiaki_reorder_queue_init_16(&q, 3, 0);
  chiaki_reorder_queue_set_drop_strategy(&q, CHIAKI_REORDER_QUEUE_DROP_STRATEGY_BEGIN);
  chiaki_reorder_queue_set_drop_cb(&q, on_drop, NULL);
  q.psrelay_late_cb = on_late;
  chiaki_reorder_queue_push(&q, 1, malloc(1));
  chiaki_reorder_queue_push(&q, 2, malloc(1));
  /* The wait for 0 gave up: the queue moves past it (as takion does). */
  chiaki_reorder_queue_drop(&q, 0);
  q.begin = 1; q.count = 2;
  uint64_t s; void *e; while(chiaki_reorder_queue_pull(&q, &s, &e)) free(e);
  chiaki_reorder_queue_push(&q, 0, malloc(1));      /* 0 turns up after all */
  chiaki_reorder_queue_push(&q, 3, malloc(1));
  void *pu; int peek_ok = chiaki_reorder_queue_peek(&q, 0, NULL, &pu) && !chiaki_reorder_queue_peek(&q, 1, NULL, NULL); /* NULL is safe */
  int ok = peek_ok && n_late == 1 && late[0] == 0 && n_drop == 0;
  chiaki_reorder_queue_push(&q, 4, malloc(1));
  chiaki_reorder_queue_push(&q, 4, malloc(1));      /* a duplicate in the queue: still dropped */
  ok &= n_drop == 1 && n_late == 1;
  chiaki_reorder_queue_fini(&q);
  printf("%s\n", ok ? "OK" : "WRONG");
  return ok ? 0 : 1;
}
"""


def test_a_video_packet_arriving_after_its_wait_is_handed_on(patched, tmp_path):
    root, _ = patched
    _run_c(tmp_path, "late", LATE_MAIN, root / "lib" / "src" / "reorderqueue.c")


GAP_MAIN = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <chiaki/takion.h>
#include <chiaki/reorderqueue.h>
#include <chiaki/time.h>
#define TAKION_AV_REORDER_TIMEOUT_US 16000
%(entry)s
%(code)s
static int got[16], n_got;
static void cb(ChiakiTakionEvent *e, void *u) { got[n_got++] = e->av->packet_index; }
static ChiakiTakion tk;
static ChiakiReorderQueue q;
static int64_t wait_start; static uint64_t wait_seq;
static void push(int seq)
{
  TakionAVPacketEntry *e = calloc(1, sizeof(*e));
  e->buf = malloc(1); e->packet.packet_index = seq;
  e->psrelay_arrived_us = chiaki_time_now_monotonic_us();
  chiaki_reorder_queue_push(&q, seq, e);
  takion_av_queue_flush_with_timeout(&tk, &q, &wait_start, &wait_seq);
}
int main(void)
{
  ChiakiLog log; chiaki_log_init(&log, 0, NULL, NULL);
  memset(&tk, 0, sizeof(tk)); tk.cb = cb; tk.log = &log;
  chiaki_reorder_queue_init_16(&q, 6, 0);
  chiaki_reorder_queue_set_drop_strategy(&q, CHIAKI_REORDER_QUEUE_DROP_STRATEGY_BEGIN);
  /* 0 and 2 are lost; 1 and 3 arrive together. */
  push(1); push(3);
  int ok = n_got == 0;                    /* waiting for 0 */
  usleep(25000);
  push(4);
  /* Both gaps have been known for 25 ms: both waits are over at once.
     (Before: only 1 came out here, and 3 and 4 waited another 16 ms.) */
  ok &= n_got == 3 && got[0] == 1 && got[1] == 3 && got[2] == 4;
  /* A fresh gap is still waited for. */
  push(6);
  ok &= n_got == 3;
  usleep(25000);
  push(7);
  ok &= n_got == 5 && got[3] == 6 && got[4] == 7;
  printf("%%s n=%%d\n", ok ? "OK" : "WRONG", n_got);
  return ok ? 0 : 1;
}
"""


def test_reorder_waits_run_from_when_a_gap_was_known_not_one_after_another(patched, tmp_path):
    import re
    root, _ = patched
    t = (root / "lib" / "src" / "takion.c").read_text(encoding="utf-8")
    entry = re.search(r"typedef struct\n\{\n\tuint8_t base_type;.*?\} TakionAVPacketEntry;", t, re.S).group(0)
    code = t[t.index("/* PSRelay: a gap is known"):t.index("static void takion_av_queues_flush_with_timeout")]
    code = code.replace("CHIAKI_LOGD(takion->log,", "if(0) printf(")
    src = root / "lib" / "src"
    _run_c(tmp_path, "gap", GAP_MAIN % {"entry": entry, "code": code},
           src / "reorderqueue.c", src / "time.c", src / "log.c")


RTT_MAIN = r"""
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <chiaki/takionsendbuffer.h>
#include <chiaki/takion.h>
ChiakiErrorCode chiaki_takion_send_raw(ChiakiTakion *t, const uint8_t *b, size_t s) { return CHIAKI_ERR_SUCCESS; }
int main(void)
{
  ChiakiTakionSendBuffer b;
  if(chiaki_takion_send_buffer_init(&b, NULL, 16)) return 1;
  int ok = b.psrelay_rtt_us == 0;
  chiaki_takion_send_buffer_push(&b, 1, malloc(4), 4);
  usleep(20000);
  chiaki_takion_send_buffer_ack(&b, 1, NULL, NULL);
  uint64_t r1 = b.psrelay_rtt_us;
  ok &= r1 >= 19000 && r1 < 80000 && b.psrelay_rtt_samples == 1;
  chiaki_takion_send_buffer_push(&b, 2, malloc(4), 4);
  chiaki_takion_send_buffer_push(&b, 3, malloc(4), 4);
  usleep(4000);
  chiaki_takion_send_buffer_ack(&b, 3, NULL, NULL); /* acks 2 as well: only 3, acked by name, is a sample */
  ok &= b.psrelay_rtt_samples == 2 && b.psrelay_rtt_us < r1;
  printf("%s %llu %llu\n", ok ? "OK" : "WRONG", (unsigned long long)r1, (unsigned long long)b.psrelay_rtt_us);
  chiaki_takion_send_buffer_fini(&b);
  return ok ? 0 : 1;
}
"""


def test_live_round_trip_from_acks(patched, tmp_path):
    root, m = patched
    c = (root / "lib" / "src" / "takionsendbuffer.c").read_text(encoding="utf-8")
    m.patch_rtt(root)
    assert (root / "lib" / "src" / "takionsendbuffer.c").read_text(encoding="utf-8") == c  # idempotent
    src = root / "lib" / "src"
    code = RTT_MAIN
    cfile = tmp_path / "rtt.c"
    cfile.write_text(code, encoding="utf-8")
    exe = tmp_path / "rtt"
    subprocess.run(["gcc", "-O1", "-w", f"-I{root}/lib/include", str(cfile), str(src / "takionsendbuffer.c"),
                    str(src / "time.c"), str(src / "log.c"), str(src / "thread.c"), "-lpthread", "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout


def test_psn_start_waits_longer_and_logs_notifications(patched):
    root, m = patched
    h = (root / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8")
    assert "#define SESSION_START_TIMEOUT_SEC 50" in h
    assert 'CHIAKI_LOGI(session->log, "PSN notification: %s"' in h and '"PS5 joined"' in h
    m.patch_psn_wait(root)
    assert (root / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8") == h


CONG_MAIN = r"""
#include <stdio.h>
#include <stdint.h>
@CODE@
int main(void)
{
  int ok = 1;
  /* A blip: one window with loss, even 20% in menus (35 packets), is told as none. */
  ok &= psrelay_report_loss(28, 7, 7) == 0 && psrelay_loss_held == 1;
  ok &= psrelay_report_loss(35, 0, 0) == 0;
  /* Loss under a second, with a clean report or two in it, is held. */
  for(int i = 0; i < 3; i++) ok &= psrelay_report_loss(700, 14, 14) == 0;
  ok &= psrelay_report_loss(700, 0, 0) == 0;
  ok &= psrelay_report_loss(700, 0, 0) == 0;
  ok &= psrelay_report_loss(700, 14, 14) == 0;
  /* v1.71: on-and-off loss is told once 5 of the last 6 reports had it
     (6 Dec 14:17: a clean report every second kept it from the PS5). */
  ok &= psrelay_report_loss(700, 14, 14) == 0;
  ok &= psrelay_report_loss(700, 14, 14) == 0;
  ok &= psrelay_report_loss(700, 0, 0) == 0;
  ok &= psrelay_report_loss(700, 14, 14) == 0;
  ok &= psrelay_report_loss(700, 14, 14) == 14;
  for(int i = 0; i < 6; i++) ok &= psrelay_report_loss(700, 0, 0) == 0;
  /* Below 1% never counts toward congestion. */
  for(int i = 0; i < 10; i++) ok &= psrelay_report_loss(700, 5, 5) == 0;
  /* Loss that lasts a second (5 reports over 1%) is told in full, and keeps being told. */
  for(int i = 0; i < 4; i++) ok &= psrelay_report_loss(700, 30, 30) == 0;
  ok &= psrelay_report_loss(700, 30, 30) == 30;
  ok &= psrelay_report_loss(700, 50, 50) == 50;
  /* It ends: clean reports again (one clean report in a lossy second is
     allowed since v1.71, two end it). */
  ok &= psrelay_report_loss(700, 0, 0) == 0;
  ok &= psrelay_report_loss(700, 0, 0) == 0;
  ok &= psrelay_report_loss(700, 30, 30) == 0;
  ok &= psrelay_report_loss(700, 0, 0) == 0;
  /* v1.64, the soft floor (4 Dec 14:59): asked 40000; the cuts went 38834,
     26614, 20586, 15251, ... At 18000 (below half) lasting 9% loss from
     other Wi-Fi traffic is held back... */
  psrelay_cc_asked_kbps = 40000; psrelay_cc_target_kbps = 18000;
  long reported = psrelay_loss_reported;
  for(int i = 0; i < 20; i++) ok &= psrelay_report_loss(700, 63, 63) == 0;
  ok &= psrelay_loss_reported == reported;
  /* ...but a link really failing (15%+) is still reported. */
  ok &= psrelay_report_loss(600, 120, 120) == 120 && psrelay_loss_reported == reported + 1;
  /* v1.69, the hard floor: at 15251 another cut (x0.77, 11743) would land
     below 30% of 40000, so not even severe loss is reported any more. */
  psrelay_cc_target_kbps = 15251;
  reported = psrelay_loss_reported;
  for(int i = 0; i < 20; i++) ok &= psrelay_report_loss(500, 220, 220) == 0;
  ok &= psrelay_loss_reported == reported;
  /* At 15600 a cut lands at 12012, just above 30%: severe loss still counts. */
  psrelay_cc_target_kbps = 15600;
  ok &= psrelay_report_loss(500, 220, 220) == 220;
  /* Above half the asked bitrate (20586), lasting loss is reported as before. */
  psrelay_cc_target_kbps = 20586;
  ok &= psrelay_report_loss(700, 63, 63) == 63;
  /* v1.69: below 90% of the asked bitrate a burst must last 2 s, not 1 s:
     9 lossy reports in a row are held, the 10th is told (v1.71: 10 of the last 12). */
  for(int i = 0; i < 12; i++) ok &= psrelay_report_loss(700, 0, 0) == 0;
  for(int i = 0; i < 9; i++) ok &= psrelay_report_loss(700, 63, 63) == 0;
  ok &= psrelay_report_loss(700, 63, 63) == 63;
  /* At the asked bitrate (38834 of 40000 is above 90%) 1 s is still enough. */
  psrelay_cc_target_kbps = 38834;
  for(int i = 0; i < 6; i++) ok &= psrelay_report_loss(700, 0, 0) == 0;
  for(int i = 0; i < 4; i++) ok &= psrelay_report_loss(700, 63, 63) == 0;
  ok &= psrelay_report_loss(700, 63, 63) == 63;
  /* Before the PS5's first target (0), nothing is held for the floors. */
  psrelay_cc_target_kbps = 0;
  ok &= psrelay_report_loss(700, 63, 63) == 63;
  printf("%s held=%ld\n", ok ? "OK" : "WRONG", psrelay_loss_held);
  return ok ? 0 : 1;
}
"""


def test_only_lasting_loss_is_reported_to_the_ps5(patched, tmp_path):
    root, m = patched
    c = (root / "lib" / "src" / "congestioncontrol.c").read_text(encoding="utf-8")
    m.patch_congestion(root)
    assert (root / "lib" / "src" / "congestioncontrol.c").read_text(encoding="utf-8") == c  # idempotent
    # The engine's loss figure is the measured one, set before the report is decided.
    assert c.index("control->packet_loss = total > 0") < c.index("lost = psrelay_report_loss(received, lost, psrelay_measured);")
    assert c.index("lost = psrelay_report_loss(received, lost, psrelay_measured);") < c.index("packet.lost = (uint16_t)lost;")
    assert "psrelay_lossy_windows = 0; /* PSRelay */" in c and "psrelay_loss_held = 0;" in c
    assert "psrelay_loss_reported = 0;" in c
    # v1.85: the bottleneck rule reads the loss measured before libchiaki's
    # packet_loss_max clamp (which runs first and caps what's told at 5%).
    assert c.index("lost = total * control->packet_loss_max;") < c.index("uint64_t psrelay_measured = (uint64_t)(control->packet_loss")
    assert "psrelay_lossy_run = 0;" in c
    # The floor's inputs: the PS5's target and the asked bitrate, set where libchiaki learns them.
    sc = (root / "lib" / "src" / "streamconnection.c").read_text(encoding="utf-8")
    assert "psrelay_cc_target_kbps = q.target_bitrate > 1000000u" in sc
    assert "psrelay_cc_asked_kbps = session->connect_info.video_profile.bitrate;" in sc
    assert sc.index("extern volatile uint32_t psrelay_cc_target_kbps;") < sc.index("psrelay_cc_target_kbps = q.target_bitrate")
    code = c[c.index("/* PSRelay: the last 16 reports"):c.index("static void *congestion_control_thread_func")]
    cfile = tmp_path / "cong.c"
    cfile.write_text(CONG_MAIN.replace("@CODE@", code), encoding="utf-8")
    exe = tmp_path / "cong"
    subprocess.run(["gcc", "-O1", "-w", str(cfile), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
