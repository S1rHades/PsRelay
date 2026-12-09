"""v1.73 PSN connect fixes in scripts/patch_libchiaki.py (patch_rudp,
patch_psn_connect), checked against the real chiaki-ng v1.10.1 source
(CHIAKI_SRC or build/chiaki-ng-src). Skipped when the source or gcc is
missing (CI's unit-test job has neither; the engine build applies the patches).

The RUDP test plays the PS5's side on a local socket pair:
  - an Ack ahead of the reply (6 Dec 14:19, "Ack instead of expected reply"):
    libchiaki sent the registration request twice; it's sent once now;
  - a 4 s blackout: libchiaki gave up after 3 s; it's ridden out now;
  - the closing Ack -> FINISH with no answer still gives up after 3 s.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_libchiaki_video import _patcher, _src

ROOT = Path(__file__).resolve().parents[1]
ORDER = ("patch_audio", "patch_quality", "patch_packetstats", "patch", "patch_session", "patch_takion",
         "patch_upnp", "patch_lost", "patch_decoder", "patch_video", "patch_net", "patch_rtt", "patch_psn_wait",
         "patch_android_psn", "patch_congestion", "patch_frames_seen", "patch_silence", "patch_rudp",
         "patch_psn_connect", "patch_psn_punch", "patch_link_watch", "patch_senkusha", "patch_psn_answer")


def test_build_applies_the_psn_patches_after_patch_session():
    text = (ROOT / "scripts" / "patch_libchiaki.py").read_text(encoding="utf-8")
    main = text[text.index('if __name__ == "__main__":'):]
    calls = re.findall(r"^\s+(patch\w*)\(", main, re.M)
    assert calls.index("patch_psn_connect") > calls.index("patch_session")
    assert "patch_rudp" in calls
    assert "patch_psn_answer" in calls and "patch_senkusha" in calls  # v1.82


@pytest.fixture(scope="module")
def patched(tmp_path_factory):
    src = _src()
    if src is None or shutil.which("gcc") is None:
        pytest.skip("no chiaki-ng source or gcc")
    tmp = tmp_path_factory.mktemp("psn")
    shutil.copytree(src / "lib", tmp / "lib")
    m = _patcher()
    for name in ORDER:
        getattr(m, name)(tmp)
    return tmp, m, src


def test_patches_apply_and_a_second_run_changes_nothing(patched, capsys):
    root, m, _ = patched
    files = ["src/remote/rudp.c", "src/remote/holepunch.c", "src/session.c", "src/ctrl.c", "include/chiaki/remote/holepunch.h"]
    before = {f: (root / "lib" / f).read_text(encoding="utf-8") for f in files}
    m.patch_rudp(root)
    m.patch_psn_connect(root)
    m.patch_psn_punch(root)
    m.patch_psn_answer(root)
    assert {f: (root / "lib" / f).read_text(encoding="utf-8") for f in files} == before


def test_psn_connect_changes_are_in_place(patched):
    root, _, _ = patched
    session = (root / "lib" / "src" / "session.c").read_text(encoding="utf-8")
    hp = (root / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8")
    # no 10 s wait for a session id the PS5 sends only after the data hole
    assert "SESSION_EXPECT_CTRL_START_MS, psrelay_pred_ctrl_start_psn, session)" in session
    # the keepalive starts after the data hole and stops before the handshake
    a = session.index("psrelay_holepunch_keepalive_start(")
    b = session.index("psrelay_holepunch_keepalive_stop(", a)
    assert a < b < session.index('"Starting Senkusha"')
    assert "psrelay_holepunch_keepalive_stop(session); /* PSRelay */" in hp  # and in fini
    # registration: 30 s, v1.71's retries too
    assert session.count("30000, session_check_state_pred_regist") == 2
    # the log-only session state requests are gone
    assert not re.search(r"^\s+http_check_session\(", hp, re.M)
    assert "chiaki_cond_signal(&session->state_cond)" not in hp


def _compiles(root, rel, extra=()):
    inc = [f"-I{root}/lib/include", f"-I{root}/lib/src", "-I/usr/include/json-c", *extra]
    return subprocess.run(["gcc", "-fsyntax-only", "-w", *inc, str(root / "lib" / rel)], capture_output=True, text=True)


@pytest.mark.parametrize("rel", ["src/remote/rudp.c", "src/session.c", "src/ctrl.c", "src/remote/holepunch.c",
                                 "src/takion.c", "src/takionsendbuffer.c", "src/remote/rudpsendbuffer.c"])
def test_patched_files_compile(patched, rel):
    root, _, src = patched
    if rel.endswith("holepunch.c"):
        for h in ("curl/curl.h", "json-c/json.h", "miniupnpc/miniupnpc.h", "event2/event.h"):
            if not Path("/usr/include", h).exists() and not Path("/usr/include/x86_64-linux-gnu", h).exists():
                pytest.skip(f"no {h}")
    out = _compiles(root, rel)
    assert out.returncode == 0, out.stderr[-3000:]


def _rudp(root, tmp_path, mode):
    exe = tmp_path / f"rudp_{root.name}"
    if not exe.exists():
        lib = root / "lib" / "src"
        srcs = [lib / "remote" / "rudp.c", lib / "remote" / "rudpsendbuffer.c", lib / "log.c", lib / "thread.c",
                lib / "stoppipe.c", lib / "random.c", lib / "time.c"]
        r = subprocess.run(["gcc", "-O1", "-w", f"-I{root}/lib/include", str(ROOT / "tests" / "rudp_harness.c"),
                            *map(str, srcs), "-lssl", "-lcrypto", "-lpthread", "-o", str(exe)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            pytest.skip("can't build the RUDP harness here: " + r.stderr[-300:])
    out = subprocess.run([str(exe), str(mode)], capture_output=True, text=True, timeout=60)
    m = re.search(r"RESULT err=(\d+) requests=(\d+) ms=(\d+)", out.stdout)
    assert m, out.stdout + out.stderr
    return int(m[1]), int(m[2]), int(m[3])


def test_rudp_waits_past_the_ps5_ack_without_sending_again(patched, tmp_path):
    root, _, src = patched
    err, requests, ms = _rudp(root, tmp_path, 1)
    assert (err, requests) == (0, 1) and ms < 900
    # libchiaki's own: the request went out twice
    err, requests, _ = _rudp(src, tmp_path, 1)
    assert requests == 2


def test_rudp_rides_out_a_4_s_blackout(patched, tmp_path):
    root, _, src = patched
    err, requests, ms = _rudp(root, tmp_path, 2)
    assert err == 0 and 4000 <= ms < 7000 and requests >= 4
    err, _, ms = _rudp(src, tmp_path, 2)
    assert err != 0 and ms < 3500  # libchiaki: gave up after 3 tries of 1 s


def test_rudp_closing_ack_still_gives_up_after_3_s(patched, tmp_path):
    root, _, _ = patched
    err, _, ms = _rudp(root, tmp_path, 3)
    assert err != 0 and 2900 <= ms < 3600


def test_hole_punch_uses_the_route_the_ps5_checks_proved(patched):
    # 7 Dec (v1.74): in every failed punch the PS5's checks came in and were
    # answered while ours got no answer; libchiaki gave up after 6 s.
    root, _, _ = patched
    hp = (root / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8")
    cc = hp[hp.rindex("static ChiakiErrorCode check_candidates("):]
    cc = cc[:cc.index("\n}\n")]
    # recorded when the PS5's check is answered...
    a = cc.index("psrelay_ps5_checks++;")
    assert cc.index("send_responseto_ps(session, response_buf") < a
    # ...and used only when the wait for answers to ours ends with none (v1.77:
    # taking it early didn't help a one-way outage, see patch_psn_punch)
    assert cc.count("selected_candidate = &candidates[psrelay_ps5_idx];") == 1
    give_up = cc.index('"check_candidates: Waiting for candidate responses timed out"')
    assert cc.rindex("if(!received_response && psrelay_ps5_idx >= 0)", 0, give_up) > 0
    assert cc.count("!received_response && psrelay_ps5_idx >= 0") == 1
    # 0.0.0.0 is never sent to
    assert 'strcmp(candidate->addr, "0.0.0.0") == 0' in cc
    assert "sa_family == AF_UNSPEC)\n                            continue;" in cc


def test_a_failed_data_hole_punch_says_why(patched):
    root, _, _ = patched
    session = (root / "lib" / "src" / "session.c").read_text(encoding="utf-8")
    a = session.index('"!! Failed to punch hole for data connection."')
    block = session[a:session.index("QUIT(quit_ctrl);", a)]
    assert "couldn't open a connection to it for the video" in block
    # the report's "PSN couldn't connect you to your PS5" ending matches it
    assert re.search(r"couldn't open a connection to it|blocking it", block)


def test_hole_punch_waits_out_a_20_s_one_way_outage(patched):
    # 7 Dec 02:06-02:15: this PC's packets didn't reach the PS5 for 10-20 s.
    root, _, _ = patched
    hp = (root / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8")
    tries = int(re.search(r"#define SELECT_CANDIDATE_TRIES (\d+)", hp).group(1))
    every = float(re.search(r"#define SELECT_CANDIDATE_TIMEOUT_SEC ([\d.]+)F", hp).group(1))
    assert tries * every >= 20


def test_a_ps5_close_after_our_side_went_dead_is_a_drop(patched):
    root, _, _ = patched
    lib = root / "lib" / "src"
    sb = (lib / "takionsendbuffer.c").read_text(encoding="utf-8")
    rsb = (lib / "remote" / "rudpsendbuffer.c").read_text(encoding="utf-8")
    tk = (lib / "takion.c").read_text(encoding="utf-8")
    ru = (lib / "remote" / "rudp.c").read_text(encoding="utf-8")
    se = (lib / "session.c").read_text(encoding="utf-8")
    assert "volatile long psrelay_link_resends_since_ack = 0;" in sb
    # every resend counts, on the Takion and the Ctrl side
    for text in (sb, rsb):
        assert text.index("psrelay_link_resends_since_ack++;") > text.index("packet->tries++;")
    # only a real ack from the PS5 resets it (not the send buffer's own drop path),
    # and v1.91: only one that acknowledges something new (not a repeated, stale ack)
    ack = tk.index("chiaki_takion_send_buffer_ack(&takion->send_buffer, cumulative_seq_num")
    assert tk.index("if(acked_seq_nums_count > 0)", ack) < tk.index("psrelay_link_resends_since_ack = 0;", ack)
    assert "psrelay_link_resends_since_ack = 0;" not in tk[:ack]
    a = ru.index("CHIAKI_EXPORT ChiakiErrorCode chiaki_rudp_ack_packet(")
    ack = ru.index("chiaki_rudp_send_buffer_ack(", a)
    assert ru.index("if(acked_seq_nums_count > 0)", ack) < ru.index("psrelay_link_resends_since_ack = 0;", ack)
    assert "psrelay_link_resends_since_ack = 0;" not in ru[a:ack]
    # fresh at each session start
    assert se.index("psrelay_link_resends_since_ack = 0;") > se.index("psrelay_ctrl_login_ok = false; /* PSRelay */")
    # the close: a drop (an error, so the app reconnects) only after a dead stretch
    a = se.index('"Remote disconnected from StreamConnection"')
    block = se[a:se.index("else if(err != CHIAKI_ERR_SUCCESS", a)]
    dead = block.index("psrelay_unacked >= PSRELAY_LINK_DEAD_RESENDS && psrelay_quiet_ms >= PSRELAY_LINK_DEAD_MS")
    assert block.index("CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED", dead) < block.index("else", dead)
    assert "The connection to your PS5 broke" in block
    # a PS5 put to rest on a healthy link is still a shutdown
    assert "CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN" in block
    assert "#define PSRELAY_LINK_DEAD_RESENDS 3" in se and "#define PSRELAY_LINK_DEAD_MS 2000" in se


def test_ps5_join_wait_and_hole_punch_waits(patched):
    # v1.82: the engine sets how long the PS5 has to join (0: the full 50 s);
    # after it joins, its connection data gets the full wait. The hole punch
    # waits are 30 s, and wait_for_session_message uses the time it's given.
    root, _, _ = patched
    hp = (root / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8")
    h = (root / "lib" / "include" / "chiaki" / "remote" / "holepunch.h").read_text(encoding="utf-8")
    assert "int psrelay_psn_join_wait_ms = 0;" in hp and "extern int psrelay_psn_join_wait_ms;" in h
    start = hp[hp.index("CHIAKI_EXPORT ChiakiErrorCode chiaki_holepunch_session_start("):]
    start = start[:start.index("\nCHIAKI_EXPORT ")]
    assert "!(session->state & (SESSION_STATE_CONSOLE_JOINED | SESSION_STATE_CUSTOMDATA1_RECEIVED))" in start
    assert "wait_for_notification(session, &notif, notif_query, psrelay_wait_ms)" in start
    assert start.count("return CHIAKI_ERR_HOST_DOWN;") == 1  # same error, so the same retry
    punch = hp[hp.index("CHIAKI_EXPORT ChiakiErrorCode chiaki_holepunch_session_punch_hole("):]
    punch = punch[:punch.index("\nCHIAKI_EXPORT ")]
    assert "SESSION_START_TIMEOUT_SEC" not in punch and punch.count("PSRELAY_PUNCH_TIMEOUT_SEC * 1000") == 3
    assert "#define PSRELAY_PUNCH_TIMEOUT_SEC 30" in hp
    wsm = hp[hp.index("static ChiakiErrorCode wait_for_session_message(\n    Session *session, SessionMessage** out,\n    uint16_t types, uint64_t timeout_ms)\n{"):]
    wsm = wsm[:wsm.index("\n}\n")]
    assert "notif_query, timeout_ms)" in wsm and "SESSION_START_TIMEOUT_SEC * 1000" not in wsm
    sk = (root / "lib" / "src" / "senkusha.c").read_text(encoding="utf-8")
    assert "#define SENKUSHA_PING_COUNT_DEFAULT 6" in sk and "#define EXPECT_PONG_TIMEOUT_MS 600" in sk


def test_engine_and_android_set_the_join_wait():
    eng = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert "psrelay_psn_join_wait_ms = cfg.psn_join_wait_s * 1000;" in eng
    assert eng.index("psrelay_psn_join_wait_ms = cfg.psn_join_wait_s") < eng.index("err = chiaki_holepunch_session_start(holepunch")
    jni = (ROOT / "android" / "app" / "src" / "main" / "cpp" / "chiaki-jni.c").read_text(encoding="utf-8")
    assert "#define PSRELAY_PSN_JOIN_WAIT_MS 20000" in jni
    assert jni.index("psrelay_psn_join_wait_ms = psrelay_psn_full_wait_next ? 0 : PSRELAY_PSN_JOIN_WAIT_MS;") < jni.index("err = chiaki_holepunch_session_start(hp")
    assert "psrelay_psn_full_wait_next = true;" in jni
    # Windows and the TV say the same thing, and it still reads as a PS5 that didn't answer
    msg = "Your PS5 didn't answer through PSN this time. Asking again with a fresh request, with more time in case it's waking from rest mode"
    assert msg in eng and msg in jni
    from psrelay.core import runner
    assert runner.StreamSession.PSN_JOIN_WAIT_S * 1000 == 20000
