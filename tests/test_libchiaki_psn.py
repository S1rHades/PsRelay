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
         "patch_psn_connect")


def test_build_applies_the_psn_patches_after_patch_session():
    text = (ROOT / "scripts" / "patch_libchiaki.py").read_text(encoding="utf-8")
    main = text[text.index('if __name__ == "__main__":'):]
    calls = re.findall(r"^\s+(patch\w*)\(", main, re.M)
    assert calls.index("patch_psn_connect") > calls.index("patch_session")
    assert "patch_rudp" in calls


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


@pytest.mark.parametrize("rel", ["src/remote/rudp.c", "src/session.c", "src/ctrl.c", "src/remote/holepunch.c"])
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
