"""v1.86: before a reconnect, is this PC's own internet losing packets?
(core/linecheck.py, the watchdog's use of it, and Android's mirror)."""

import re
import socket
import struct
import threading
from pathlib import Path

from psrelay.core import linecheck
from psrelay.core.config import WatchdogSettings
from psrelay.core.watchdog import State, Watchdog
from tests.test_watchdog import Clock, FakeChiaki, run

ROOT = Path(__file__).resolve().parents[1]


def test_verdict_counts_only_servers_that_answered():
    assert linecheck.verdict({"a": 25, "b": 25}, {"a": 25, "b": 25}) == 0.0
    assert linecheck.verdict({"a": 25, "b": 25}, {"a": 22, "b": 23}) == 10.0  # 7 Dec: 6-11%
    assert linecheck.verdict({"a": 25, "b": 25}, {"a": 25, "b": 0}) == 0.0  # b blocked, not loss
    assert linecheck.verdict({"a": 25, "b": 25}, {}) is None  # can't tell
    assert linecheck.lossy(6.0) and linecheck.lossy(5.0) and not linecheck.lossy(4.0) and not linecheck.lossy(None)


def test_query_is_a_root_ns_question():
    q = linecheck.query(0x1234)
    assert struct.unpack(">HHHHHH", q[:12]) == (0x1234, 0x0100, 1, 0, 0, 0)
    assert q[12:] == b"\x00\x00\x02\x00\x01"


def _fake_resolver(drop_every: int):
    """A local UDP 'resolver' echoing the query id, dropping every Nth query."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    srv.settimeout(0.2)
    stop = threading.Event()

    def serve():
        n = 0
        while not stop.is_set():
            try:
                data, addr = srv.recvfrom(512)
            except socket.timeout:
                continue
            except OSError:
                return
            n += 1
            if drop_every and n % drop_every == 0:
                continue
            srv.sendto(data[:2] + b"\x81\x80" + data[4:], addr)

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    return srv, stop


def test_measure_against_a_local_resolver():
    srv, stop = _fake_resolver(drop_every=10)
    try:
        port = srv.getsockname()[1]
        pct = linecheck.measure(servers=("127.0.0.1",), probes=40, interval=0.005, reply_wait=0.3, port=port)
        assert pct == 10.0
        clean, stop2 = _fake_resolver(drop_every=0)
        try:
            assert linecheck.measure(servers=("127.0.0.1",), probes=20, interval=0.005, reply_wait=0.3,
                                     port=clean.getsockname()[1]) == 0.0
        finally:
            stop2.set()
            clean.close()
    finally:
        stop.set()
        srv.close()


def test_nobody_answering_means_cant_tell():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]  # bound, never answers
    try:
        assert linecheck.measure(servers=("127.0.0.1",), probes=5, interval=0.005, reply_wait=0.1, port=port) is None
    finally:
        s.close()


def _wd(loss, **cfg):
    clock = Clock()
    launched, reasons = [], []
    checks = []

    def launch():
        p = FakeChiaki(clock, rate_kbps=lambda t: 30000 if t < 10 else 0)
        launched.append(p)
        return p

    def check():
        checks.append(clock.t)
        return loss[0]

    wd = Watchdog(WatchdogSettings(stall_timeout_s=4, max_recoveries=5, **cfg), launch, lambda p: setattr(p, "killed", True),
                  on_change=lambda s: reasons.append(s.reason), clock=clock, line_check=check, line_check_sync=True)
    return wd, clock, launched, reasons, checks


def test_a_lossy_internet_holds_reconnects_and_says_so():
    # 7 Dec 20:00-20:15: the line lost 6-11% to anywhere; 5 reconnects in ~4 min.
    loss = [9.0]
    wd, clock, launched, reasons, checks = _wd(loss)
    wd.start()
    run(wd, clock, 16)  # streams 10 s, stalls, first drop
    assert checks, "checked at the drop"
    assert any("losing packets" in r and "9%" in r for r in reasons)
    assert wd.status.state == State.RECOVERING and wd.status.line_loss_pct == 9.0
    n = len(launched)
    run(wd, clock, 14)
    assert len(launched) == n  # still waiting (15 s)
    # Waits grow while it stays lossy: 15, then 30 s.
    run(wd, clock, 20)
    assert len(launched) == n and any("Checking again in 30s" in r for r in reasons)
    # The line recovers: the next check lets the reconnect go.
    loss[0] = 0.0
    for _ in range(80):
        run(wd, clock, 0.5)
        if len(launched) > n:
            break
    assert len(launched) == n + 1
    assert wd.status.line_loss_pct is None


def test_a_clean_internet_reconnects_as_before():
    wd, clock, launched, reasons, checks = _wd([0.0])
    wd.start()
    run(wd, clock, 16)
    assert len(launched) == 2 and checks
    assert not any("losing packets" in r for r in reasons)


def test_cant_tell_reconnects_as_before():
    wd, clock, launched, reasons, checks = _wd([None])
    wd.start()
    run(wd, clock, 16)
    assert len(launched) == 2


def test_retry_now_skips_the_check():
    wd, clock, launched, reasons, checks = _wd([20.0])
    wd.start()
    run(wd, clock, 16)
    n = len(launched)
    wd.retry_now()
    run(wd, clock, 1)
    assert len(launched) == n + 1


def test_runner_wires_the_check():
    src = (ROOT / "psrelay/core/runner.py").read_text(encoding="utf-8")
    assert "line_check=linecheck.measure" in src


def test_android_uses_the_same_rule():
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/LineCheck.kt").read_text(encoding="utf-8")
    for name, value in (("PROBES", linecheck.PROBES), ("LOSS_PCT", linecheck.LOSS_PCT)):
        m = re.search(rf"const val {name} = ([\d.]+)", kt)
        assert m and float(m.group(1)) == float(value), name
    assert '"1.1.1.1", "8.8.8.8"' in kt
    api = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert "LineCheck.measure()" in api and "LineCheck.message(" in api and "LineCheck.lossy(" in api


def test_a_missing_stream_ack_gets_a_clear_reason():
    from psrelay.core.report import explain

    for text in ("The PS5 didn't confirm the start of the stream: packets were lost on the way",
                 "The connection to the PS5 failed while the stream was starting", "Unknown"):
        e = explain(text)
        assert e.kind == "network" and "while the stream was starting" in e.title, text
    patch = (ROOT / "scripts/patch_libchiaki.py").read_text(encoding="utf-8")
    assert "patch_quit_reasons(Path(sys.argv[1]))" in patch
    engine = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
    assert "e->quit.reason == CHIAKI_QUIT_REASON_NONE ?" in engine


def test_hdr_is_asked_for_only_when_the_screen_shows_it():
    # v1.86: 7 Dec, HEVC HDR asked on a laptop with Windows HDR off: tone
    # mapped, duller than PXPlay. The engine asks for SDR then; Android too.
    engine = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
    i = engine.index("display_hdr_refresh(true);\n\tSetTimer(hwnd, HDR_TIMER")
    block = engine[i:i + 900]
    assert "cfg.codec == CHIAKI_CODEC_H265_HDR && !disp_hdr" in block and "cfg.codec = CHIAKI_CODEC_H265;" in block
    assert engine.index("display_hdr_refresh(true);\n\tSetTimer(hwnd, HDR_TIMER") < engine.index("if(!init_decoder(codec))")
    api = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/PsrApi.kt").read_text(encoding="utf-8")
    assert "p.codec == Codec.CODEC_H265_HDR && !screenHdr()" in api and "HDR_TYPE_HDR10" in api


def test_strong_recovery_holds_as_briefly_as_smart():
    engine = (ROOT / "engine/psrelay_engine.c").read_text(encoding="utf-8")
    assert "#define HOLD_CAP_STRONG 100.0" in engine and "#define HOLD_CAP_SMART 100.0" in engine


def test_android_refresh_checks_the_line_first():
    act = (ROOT / "android/app/src/main/java/com/metallic/chiaki/stream/StreamActivity.kt").read_text(encoding="utf-8")
    assert "LineCheck.lossy(pct)" in act and "r.retryLater()" in act
