"""PSRelay's own engine: what it's told, and when PSRelay uses it."""
from types import SimpleNamespace

import time

from psrelay.core import chiaki, engine, network, psn, runner
from psrelay.core.config import AppConfig, Console, StreamSettings

HOST = {"nickname": "PS5-1", "regist_key": b"1a2b3c4d" + bytes(8), "rp_key": bytes(range(16)),
        "target": 1000100, "mac": b"\x01\x02\x03\x04\x05\x06", "psn_only": False}


def parse(text):
    assert text.endswith("END\n")
    return dict(line.split("=", 1) for line in text.splitlines()[:-1])


def test_connect_config_has_what_libchiaki_needs():
    s = StreamSettings(bitrate_mbps=25, resolution=720, fps=60, codec="h264", hw_decoder="auto")
    c = parse(engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s))
    assert c["host"] == "192.168.1.20" and c["ps5"] == "1"
    assert bytes.fromhex(c["regist_key"]) == b"1a2b3c4d" + bytes(8)  # 16 bytes, zero-padded
    assert bytes.fromhex(c["morning"]) == bytes(range(16))
    assert (c["width"], c["height"], c["fps"], c["bitrate_kbps"], c["codec"]) == ("1280", "720", "60", "25000", "h264")
    assert c["decoder"] == "vulkan"
    s.hw_decoder = "none"
    assert parse(engine.connect_config(Console("PS5", "1.2.3.4", "n"), HOST, s))["decoder"] == "software"


def start(monkeypatch, engine_setting, exe="engine.exe", host=HOST):
    launched = {}
    store = chiaki.MemoryStore()
    monkeypatch.setattr(chiaki, "find_chiaki", lambda p: chiaki.Path("chiaki.exe"))
    monkeypatch.setattr(chiaki, "detect_store", lambda exe: store)
    monkeypatch.setattr(chiaki, "apply_stream_settings", lambda *a, **k: {})
    monkeypatch.setattr(chiaki, "registered_hosts", lambda: [host])
    monkeypatch.setattr(network, "console_awake", lambda *a, **k: True)
    monkeypatch.setattr(engine, "find_engine", lambda: chiaki.Path(exe) if exe else None)
    monkeypatch.setattr(engine, "owner_window", lambda: None)
    monkeypatch.setattr(runner.StreamSession, "_launch", lambda self, cmd, wd, stdin_text=None: launched.update(cmd=cmd, stdin=stdin_text))
    cfg = AppConfig()
    cfg.stream.engine = engine_setting
    events = []
    s = runner.StreamSession(cfg, Console("PS5", "192.168.1.20", "PS5-1"), events.append)
    s._start()
    return s, launched, events


def test_own_engine_gets_keys_on_stdin_not_the_command_line(monkeypatch):
    s, launched, _ = start(monkeypatch, "psrelay")
    assert s.engine == "psrelay" and launched["cmd"] == ["engine.exe"]
    text = launched["stdin"]() if callable(launched["stdin"]) else launched["stdin"]
    assert "regist_key=" in text and all("1a2b" not in a for a in launched["cmd"])


def test_psrelay_engine_streams_whatever_the_old_setting_said(monkeypatch):
    s, launched, _ = start(monkeypatch, "chiaki")  # a config saved before v1.21
    assert s.engine == "psrelay" and launched["cmd"] == ["engine.exe"]


def test_no_chiaki_ng_fallback_missing_engine_or_keys_fail_clearly(monkeypatch):
    s, launched, events = start(monkeypatch, "psrelay", exe=None)
    assert not launched and "streaming engine is missing" in events[-1]["reason"]
    s, launched, events = start(monkeypatch, "psrelay", host={**HOST, "psn_only": True})
    assert not launched and "needs pairing on this network" in events[-1]["reason"]


ACC = psn.Account("p", "KgAAAAAAAAA=", "42", "RT", auth_token="AT", expires_at=time.time() + 3600,
                  duid=psn.DUID_PREFIX + "ab" * 16)


def test_sign_in_url_carries_a_pc_id_like_chiaki_ng():
    d = psn.new_duid()
    assert d.startswith("0000000700410080") and len(d) == 48
    assert "duid=" + d in psn.authorize_url(d)
    assert not psn.Account("p", "a", "1").remote_ready  # signed in before v1.13


def away(monkeypatch, console, acc=ACC, consoles=()):
    launched = {}
    monkeypatch.setattr(chiaki, "find_chiaki", lambda p: chiaki.Path("chiaki.exe"))
    monkeypatch.setattr(chiaki, "detect_store", lambda exe: chiaki.MemoryStore())
    monkeypatch.setattr(chiaki, "apply_stream_settings", lambda *a, **k: {})
    monkeypatch.setattr(chiaki, "registered_hosts", lambda: [HOST])
    monkeypatch.setattr(network, "console_awake", lambda *a, **k: None)  # not on this network
    monkeypatch.setattr(network, "discover", lambda *a, **k: [])
    monkeypatch.setattr(engine, "find_engine", lambda: chiaki.Path("engine.exe"))
    monkeypatch.setattr(engine, "owner_window", lambda: None)
    monkeypatch.setattr(psn, "ensure_fresh", lambda a: a)
    monkeypatch.setattr(psn, "list_consoles", lambda tok: list(consoles))
    monkeypatch.setattr(runner.StreamSession, "_launch", lambda self, cmd, wd, stdin_text=None: launched.update(cmd=cmd, wd=wd, stdin=stdin_text))
    cfg = AppConfig()
    cfg.stream.engine = "psrelay"
    events = []
    s = runner.StreamSession(cfg, console, events.append, psn_account=acc)
    s._start()
    return s, launched, events


def test_own_engine_connects_through_psn_away_from_home(monkeypatch):
    s, launched, _ = away(monkeypatch, Console("Living Room", "192.168.1.20", "PS5-1"),
                          consoles=[{"duid": "aa11", "name": "PS5-1", "remote_play": True}])
    assert s.mode == "away" and s.engine == "psrelay" and launched["wd"].handshake_timeout_s >= 60
    c = parse(launched["stdin"]())  # built fresh on every (re)start: fresh PSN token
    assert c["duid"] == "aa11" and c["psn_token"] == "AT" and c["psn_account_id"] == "KgAAAAAAAAA="
    assert "regist_key" not in c  # pairs over the PSN tunnel instead


def test_psn_only_console_uses_its_own_duid_even_at_home(monkeypatch):
    s, launched, _ = away(monkeypatch, Console("Holiday", "", "Holiday PS5", duid="bb22"))
    assert s.engine == "psrelay" and parse(launched["stdin"]())["duid"] == "bb22"


def test_the_ps5_gets_20_s_to_join_and_the_full_wait_after_a_no_answer(monkeypatch):
    # v1.82: an answering PS5 joins within about 18 s (laptop logs, 29 Nov-7 Dec);
    # the try after one it didn't answer gets libchiaki's full wait (0), in
    # case it's waking from rest mode, then it's 20 s again.
    s, launched, _ = away(monkeypatch, Console("Holiday", "", "Holiday PS5", duid="bb22"))
    first = parse(launched["stdin"]())
    assert first["psn_join_wait_s"] == "20"
    s._engine_line("QUIT 2 Your PS5 didn't answer through PSN this time. Asking again with a fresh request\n")
    assert parse(launched["stdin"]())["psn_join_wait_s"] == "0"
    assert parse(launched["stdin"]())["psn_join_wait_s"] == "20"
    s._engine_line("QUIT 2 PSN found your PS5 but couldn't open a connection to it\n")  # it did answer
    assert parse(launched["stdin"]())["psn_join_wait_s"] == "20"


def test_old_sign_in_asks_to_sign_in_again(monkeypatch):
    old = psn.Account("p", "KgAAAAAAAAA=", "42", "RT", auth_token="AT", expires_at=time.time() + 3600)
    s, launched, events = away(monkeypatch, Console("Holiday", "", "Holiday PS5", duid="bb22"), acc=old)
    assert not launched and "sign in to PSN once more" in events[-1]["reason"]


def test_console_missing_from_psn_account(monkeypatch):
    s, launched, events = away(monkeypatch, Console("Living Room", "192.168.1.20", "PS5-1"), consoles=[])
    assert not launched and "isn't on your PSN account" in events[-1]["reason"]


def test_engine_extra_lines_reach_the_engine():
    from psrelay.core import engine
    from psrelay.core.config import Console, StreamSettings

    s = StreamSettings(overlay="side")
    c = parse(engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s, {"menu_hold_ms": 600, "overlay": 2}))
    assert c["menu_hold_ms"] == "600" and c["overlay"] == "2"


def test_overlay_setting_is_normalised():
    from psrelay.core.config import StreamSettings

    assert StreamSettings(overlay="bogus").normalised().overlay == "off"
    assert StreamSettings(overlay="top").normalised().overlay == "top"


def test_engine_is_asked_to_quit_before_being_killed():
    """A graceful QUIT lets the engine tell the PS5 the session is over."""
    import subprocess
    import sys

    from psrelay.core import runner

    script = "import sys\nfor line in sys.stdin:\n    if line.strip() == 'QUIT':\n        print('bye', flush=True)\n        sys.exit(0)\n"
    proc = subprocess.Popen([sys.executable, "-c", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    class H:
        def __init__(self, p):
            self.proc = p

        def send(self, c):
            self.proc.stdin.write(c + "\n")
            self.proc.stdin.flush()

    t = time.monotonic()
    runner.kill_tree(H(proc))
    assert proc.returncode == 0 and proc.stdout.read().strip() == "bye"
    assert time.monotonic() - t < runner.GRACEFUL_QUIT_S


def test_closing_the_stream_window_ends_the_stream_without_reconnecting(monkeypatch):
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console

    s = runner.StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), lambda e: None)
    stopped = []
    monkeypatch.setattr(s, "stop", lambda: stopped.append(True))
    s._engine_line("QUIT 0 You closed the stream\n")
    for _ in range(50):
        if stopped:
            break
        time.sleep(0.01)
    assert stopped and s.report.ending().kind == "user"


def test_engine_stopped_by_psrelay_does_not_end_the_stream(monkeypatch):
    """A reconnect asks the engine to quit; its "Stopped" must not read as the user ending it."""
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console

    s = runner.StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), lambda e: None)
    stopped = []
    monkeypatch.setattr(s, "stop", lambda: stopped.append(True))
    s._engine_line("QUIT 0 Stopped\n")
    s._engine_line("QUIT 2 The picture froze: no new frames from the PS5 for a few seconds\n")
    time.sleep(0.05)
    assert not stopped


def test_reconnect_detaches_the_old_engine_before_it_quits(monkeypatch):
    """Control Center > Reconnect: while the old engine takes its few seconds to
    quit, the watchdog must not see its clean exit and end the stream."""
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console
    from psrelay.core.watchdog import Watchdog, State
    from psrelay.core.config import WatchdogSettings

    events = []
    s = runner.StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), events.append)

    class H:
        exited = False
        def poll(self): return 0 if self.exited else None
        def inbound_bytes(self): return None
        def is_hung(self): return False
        video_started = True

    old = H()
    s.watchdog = Watchdog(WatchdogSettings(), launch=H, kill=lambda h: None, on_change=s._on_watchdog)
    s.watchdog.handle = old
    s.watchdog.status.state = State.STREAMING

    def slow_graceful_kill(h):  # the engine exits 0, then kill_tree returns
        h.exited = True
        s.watchdog.tick()       # the watchdog thread ticks meanwhile
    monkeypatch.setattr(runner, "kill_tree", slow_graceful_kill)
    s.exe = None
    s.reconnect()
    states = [e.get("state") for e in events if e.get("type") == "watchdog"]
    # v1.69: the reconnecting screen first (not a drop), then the new engine.
    assert "stopped" not in states and states[:2] == ["recovering", "starting"]
    assert [e for e in events if e.get("type") == "watchdog"][0]["manual"] is True
    s.watchdog.shutdown()


def test_ps5_refusing_1440p_reconnects_at_1080p_without_using_a_reconnect():
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console, WatchdogSettings
    from psrelay.core.watchdog import Watchdog, State

    cfg = AppConfig()
    cfg.stream.resolution = 1440
    events = []
    s = runner.StreamSession(cfg, Console("PS5", "192.168.1.20", "PS5-1"), events.append)
    assert s._stream().resolution == 1440

    class H:
        def poll(self): return 2
        def inbound_bytes(self): return None
        def is_hung(self): return False

    clock = [0.0]
    s.watchdog = Watchdog(WatchdogSettings(), launch=H, kill=lambda h: None, on_change=s._on_watchdog, clock=lambda: clock[0])
    s.watchdog.start()
    s._engine_line("QUIT 2 Nagare did not init! AvCap failed to initialize video: [InitResult:-6]\n")
    s.watchdog.tick()  # the engine has quit with code 2
    st = s.watchdog.status
    assert st.state == State.RECOVERING and st.recoveries == 0 and not s.watchdog._fault_times
    assert s.watchdog._relaunch_at <= clock[0]          # straight away, no back-off
    assert s._stream().resolution == 1080 and cfg.stream.resolution == 1440  # the saved setting is untouched
    assert any(e.get("type") == "notice" and "1440p" in e["text"] for e in events)
    s._engine_line("QUIT 2 Nagare did not init! AvCap failed\n")   # at 1080p too: a normal failure now
    assert s._res_cap == 1080


def test_cancel_while_waking_the_ps5_stops_before_the_engine_starts(monkeypatch):
    import threading
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console

    events = []
    s = runner.StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), events.append)
    monkeypatch.setattr(runner.chiaki, "wake_credential", lambda key: "cred", raising=False)
    monkeypatch.setattr(s, "_registered_host", lambda: {"regist_key": "x"})

    class Net:
        def send_wakeup(self, host, cred): pass
        def console_awake(self, host): return False

    launched = []
    monkeypatch.setattr(s, "_launch_locked", lambda *a, **k: launched.append(a))
    s._connecting = True
    assert s.active
    t = threading.Thread(target=lambda: (s._wake(Net()), s._launch(["engine.exe"], None)))
    t.start()
    time.sleep(0.2)
    s.stop()                     # Circle on "Waking your PS5…"
    t.join(3)
    assert not t.is_alive() and not launched
    s._connecting = False
    assert not s.active
    s._fail("PS5 didn't answer")
    assert not any(e.get("state") == "failed" for e in events)  # no failure screen after a cancel


def test_a_resolution_refused_through_psn_is_remembered(tmp_path, monkeypatch):
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console
    cfg = AppConfig()
    monkeypatch.setattr(cfg, "save", lambda *a: None)
    cfg.stream.resolution = 1440
    con = Console("PS5", "", "PS5-1", duid="d")
    events = []
    s = runner.StreamSession(cfg, con, events.append)
    s.mode = "away"
    s._engine_line("QUIT 2 Nagare did not init! AvCap failed\n")
    assert con.refused_res_psn == 1440
    # next stream: straight to 1080p, with a note
    s2 = runner.StreamSession(cfg, con, events.append)
    s2.mode = "away"
    assert s2._stream().resolution == 1080
    assert any("doesn't stream 1440p" in e.get("text", "") for e in events)
    s2.watchdog = SimpleNamespace(handle=None, start=lambda: None, start_unless_stopped=lambda: True, _thread=SimpleNamespace(is_alive=lambda: True))
    # a plain Reconnect (to restore a bitrate stuck low) keeps 1080p: no wasted connect
    s2.reconnect()
    assert con.refused_res_psn == 1440 and s2._stream().resolution == 1080
    # a resolution picked in the Control Center, then Reconnect: tries it again
    s2.resolution_chosen()
    s2.reconnect()
    assert con.refused_res_psn == 0 and s2._stream().resolution == 1440
    s2.reconnect()  # the choice applies to that one reconnect only
    assert s2._stream().resolution == 1440


def test_connect_via_psn_skips_the_home_network_search(monkeypatch):
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console
    cfg = AppConfig()
    con = Console("PS5", "192.168.1.20", "PS5-1", route="psn")
    s = runner.StreamSession(cfg, con, lambda e: None, psn_account=SimpleNamespace(remote_ready=True))
    assert s.report.route == "away"
    import psrelay.core.engine as eng
    monkeypatch.setattr(eng, "find_engine", lambda: "engine.exe")
    searched, went = [], []
    monkeypatch.setattr(s, "_find_on_lan", lambda net: searched.append(1))
    import psrelay.core.network as network
    monkeypatch.setattr(network, "console_awake", lambda host: searched.append(2) or True)
    monkeypatch.setattr(s, "_start_own_engine_psn", lambda duid: went.append(duid))
    s._start()
    assert went == [""] and not searched


def test_connect_via_home_never_falls_back_to_psn(monkeypatch):
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console
    import psrelay.core.engine as eng, psrelay.core.network as network
    con = Console("PS5", "192.168.1.20", "PS5-1", route="home")
    s = runner.StreamSession(AppConfig(), con, lambda e: None, psn_account=SimpleNamespace(remote_ready=True))
    monkeypatch.setattr(eng, "find_engine", lambda: "engine.exe")
    monkeypatch.setattr(network, "console_awake", lambda host: None)
    monkeypatch.setattr(s, "_find_on_lan", lambda net: None)
    psn, home = [], []
    monkeypatch.setattr(s, "_start_own_engine_psn", lambda duid: psn.append(1))
    monkeypatch.setattr(s, "_start_own_engine", lambda: home.append(1))
    s._start()
    assert home == [1] and not psn


def test_console_route_is_saved_and_checked():
    from psrelay.core.config import Console
    assert Console.from_dict({"name": "A", "host": "192.168.1.2", "nickname": "A", "route": "psn"}).route == "psn"
    assert Console.from_dict({"name": "A", "host": "", "nickname": "A", "duid": "d", "route": "home"}).route == "auto"
    assert Console.from_dict({"name": "A", "host": "192.168.1.2", "nickname": "A", "route": "x"}).route == "auto"
    assert Console.from_dict({"name": "A", "host": "192.168.1.2", "nickname": "A"}).route == "auto"


def test_loss_count_patch_reports_no_loss_for_late_packets():
    """libchiaki's sequence loss formula, before and after PSRelay's patch:
    a late or duplicate packet made it report the whole window as lost."""
    import importlib.util, sys
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("plc", Path(__file__).resolve().parents[1] / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, ["x"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    assert "seq_diff : seq_diff - stats->seq_received" in m.PSTATS_OLD
    assert "? 0 : seq_diff - stats->seq_received" in m.PSTATS_NEW

    def old(seq_min, seq_max, received):
        diff = (seq_max - seq_min) % (1 << 64)
        return diff if received > diff else diff - received

    def new(seq_min, seq_max, received):
        diff = (seq_max - seq_min) & 0xFFFF
        return 0 if received >= diff else diff - received

    # 20 sound packets in the window plus one late from the window before.
    assert old(100, 120, 21) == 20 and new(100, 120, 21) == 0
    # Two really missing: both formulas agree.
    assert old(100, 120, 18) == 2 and new(100, 120, 18) == 2
    # The 16-bit counter wraps inside the window.
    assert new(65530, 4, 10) == 0


def _chiaki_src():
    import os
    from pathlib import Path
    for c in (os.environ.get("CHIAKI_SRC"), Path(__file__).resolve().parents[1] / "build" / "chiaki-ng-src"):
        if c and (Path(c) / "lib" / "src" / "audioreceiver.c").exists():
            return Path(c)
    return None


def test_sound_backup_copies_are_used_before_a_frame_is_invented(tmp_path):
    """Feeds sound packets (1 new frame + 2 backup copies, like the PS5's) into
    libchiaki's real receiver, patched by scripts/patch_libchiaki.py. A lost or
    out-of-order packet must cost nothing; only frames with no copy left are
    invented. Needs a chiaki-ng v1.10.1 checkout (CHIAKI_SRC or build/)."""
    import importlib.util, shutil, subprocess, sys
    from pathlib import Path
    import pytest
    src = _chiaki_src()
    if src is None or shutil.which("gcc") is None:
        pytest.skip("no chiaki-ng source or gcc")
    shutil.copytree(src / "lib", tmp_path / "lib")
    spec = importlib.util.spec_from_file_location("plc", Path(__file__).resolve().parents[1] / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, ["x"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    m.patch_audio(tmp_path)
    exe = tmp_path / "h"
    subprocess.run(["gcc", "-O1", "-w", f"-I{tmp_path}/lib/include", "-DPATCHED", "-DLATE=psrelay_audio_late",
                    str(tmp_path / "lib" / "src" / "audioreceiver.c"),
                    str(Path(__file__).with_name("audioreceiver_harness.c")), "-o", str(exe)], check=True)

    def run(order):
        out = subprocess.run([str(exe), ",".join(map(str, order))], capture_output=True, text=True, check=True).stdout
        return {k: int(v) for k, v in (x.split("=") for x in out.split("|")[0].split())}

    base = list(range(100, 131))
    lost1 = [f for f in base if f != 115]
    swap = base[:15] + [116, 115] + base[17:]
    lost3 = [f for f in base if f not in (115, 116, 117)]
    late3 = lost3[:lost3.index(121) + 1] + [115, 116, 117] + lost3[lost3.index(121) + 1:]
    assert run(base)["concealed"] == 0
    assert run(lost1)["concealed"] == 0          # the next packet's copy is used
    assert run(swap)["concealed"] == 0           # out of order: waited for
    assert run(lost3)["concealed"] == 1          # only the frame with no copy left
    r = run(late3)
    assert r["concealed"] == 1 and r["late"] == 1  # came 60 ms late: invented, counted


def test_a_resolution_refused_at_home_is_remembered_too(tmp_path, monkeypatch):
    # v1.90 (9 Dec): 1440p refused on the home network was tried again every stream (38 s each).
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console
    cfg = AppConfig()
    monkeypatch.setattr(cfg, "save", lambda *a: None)
    cfg.stream.resolution = 1440
    con = Console("PS5", "192.168.1.20", "PS5-1")
    events = []
    s = runner.StreamSession(cfg, con, events.append)
    s.mode = "home"
    s._engine_line("QUIT 2 AvCap failed to initialize video: [InitResult:-6]\n")
    assert con.refused_res_home == 1440 and con.refused_res_psn == 0
    s2 = runner.StreamSession(cfg, con, events.append)
    s2.mode = "home"
    assert s2._stream().resolution == 1080
    assert any("doesn't stream 1440p on your home network" in e.get("text", "") for e in events)
    s3 = runner.StreamSession(cfg, con, events.append)
    s3.mode = "away"  # through PSN it may still work: only that route's memory counts
    assert s3._stream().resolution == 1440
    back = Console.from_dict({"name": "PS5", "host": "192.168.1.20", "nickname": "PS5-1", "refused_res_home": 1440})
    assert back.refused_res_home == 1440
