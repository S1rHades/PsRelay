"""Who gets the controller when the Control Center closes."""

from types import SimpleNamespace

import sys
import types

try:
    import webview  # noqa: F401
except ImportError:  # CI without a GUI toolkit: these tests never touch the GUI
    sys.modules["webview"] = types.SimpleNamespace(screens=[], windows=[])

from psrelay.core.watchdog import State  # noqa: E402
from psrelay.ui.app import Shell  # noqa: E402


def make_shell(state):
    sh = Shell.__new__(Shell)
    sh.overlay_open = True
    sh.gamepad = SimpleNamespace(streaming=False)
    sh.overlay = SimpleNamespace(hide=lambda: None)
    sh.embed = None
    wd = SimpleNamespace(status=SimpleNamespace(state=state), handle=None)
    from psrelay.core.runner import StreamSession
    s = StreamSession.__new__(StreamSession)
    s.watchdog = wd
    sh.session = s
    return sh


def test_closing_the_control_center_while_streaming_hands_the_pad_back_to_the_engine():
    sh = make_shell(State.STREAMING)
    sh.hide_overlay()
    assert sh.gamepad.streaming is True


def test_closing_it_during_a_reconnect_keeps_the_pad_on_the_reconnecting_screen():
    sh = make_shell(State.RECOVERING)
    sh.hide_overlay()
    assert sh.gamepad.streaming is False


def _cc_shell(tmp_path, monkeypatch):
    from psrelay.core.config import AppConfig
    sh = make_shell(State.STREAMING)
    sh.cfg = AppConfig()
    monkeypatch.setattr(sh.cfg, "save", lambda: None)
    sh.main = SimpleNamespace(evaluate_js=lambda js: None)
    sent, wifi = [], []
    sh.session.send = sent.append
    sh.session.set_wifi_mode = wifi.append
    sh.session.engine = "psrelay"
    sh.api = SimpleNamespace(reconnect=lambda *why: sent.append("RECONNECT"))
    return sh, sent, wifi


def test_control_center_settings_are_saved(tmp_path, monkeypatch):
    sh, sent, wifi = _cc_shell(tmp_path, monkeypatch)
    sh._cc_event("CCSET", ["volume", "65"])
    sh._cc_event("CCSET", ["bitrate", "40"])
    sh._cc_event("CCSET", ["picture", "720", "60"])
    sh._cc_event("CCSET", ["overlay", "side"])
    sh._cc_event("CCSET", ["recovery", "strong"])
    sh._cc_event("CCSET", ["fsr_sharpness", "0.5"])
    sh._cc_event("CCSET", ["wifi_mode", "0"])
    st = sh.cfg.stream
    assert (st.volume, st.bitrate_mbps, st.resolution, st.fps, st.overlay, st.recovery, st.fsr_sharpness, st.wifi_mode) == \
        (65, 40, 720, 60, "side", "strong", 0.5, False)
    assert wifi == [False]
    sh._cc_event("CCACT", ["reconnect"])
    assert sent[-1] == "RECONNECT"


def test_control_center_2k_4k_means_upscaled_1080p(tmp_path, monkeypatch):
    sh, sent, wifi = _cc_shell(tmp_path, monkeypatch)
    st = sh.cfg.stream
    sh._cc_event("CCSET", ["picture", "1440", "60"])
    assert (st.resolution, st.upscale_to, st.fps) == (1080, "1440", 60)  # the PS5 is asked for 1080p
    sh._cc_event("CCSET", ["picture", "2160", "30"])
    assert (st.resolution, st.upscale_to, st.fps) == (1080, "1440", 30)  # v1.91: no 4K, 2K
    sh._cc_event("CCSET", ["picture", "1080", "60"])
    assert (st.resolution, st.upscale_to) == (1080, "screen")


def test_held_button_asks_the_engine_to_open_never_to_toggle(tmp_path, monkeypatch):
    sh, sent, _ = _cc_shell(tmp_path, monkeypatch)
    sh._menu_gesture()
    assert sent == ["CC OPEN"]
    sh._last_menu = 0
    sh._cc_event("CC", ["1"])          # the engine saw the same hold and opened it
    sh._menu_gesture()
    assert sent == ["CC OPEN"]          # nothing more: it can't close what it just opened


def test_engine_control_center_lines_become_events():
    from psrelay.core import runner
    from psrelay.core.config import AppConfig, Console
    events = []
    s = runner.StreamSession(AppConfig(), Console("PS5", "192.168.1.20", "PS5-1"), events.append)
    s._engine_line("CCSET picture 1080 60")
    s._engine_line("CCACT end")
    assert events == [{"type": "cc", "kind": "CCSET", "args": ["picture", "1080", "60"]},
                      {"type": "cc", "kind": "CCACT", "args": ["end"]}]


def test_old_control_center_window_never_opens_over_a_stream(tmp_path, monkeypatch):
    sh, sent, _ = _cc_shell(tmp_path, monkeypatch)
    shown = []
    sh.overlay = SimpleNamespace(show=lambda: shown.append(1), hide=lambda: None, restore=lambda: None,
                                 resize=lambda w, h: None, move=lambda x, y: None)
    sh.overlay_open = False
    sh.show_overlay()
    assert sent == ["CC OPEN"] and not shown and not sh.overlay_open


def test_install_takes_the_newest_release_not_the_one_found_at_startup(tmp_path, monkeypatch):
    """v1.34 was installed an hour after v1.35 came out: Install used the release
    remembered from an earlier check."""
    import threading as th
    from psrelay.core import updater

    sh, _, _ = _cc_shell(tmp_path, monkeypatch)
    sh.session = None
    sh.update = {}
    sh._push = lambda w, p: None
    old = SimpleNamespace(version="1.34", as_dict=lambda: {"version": "1.34"})
    new = SimpleNamespace(version="1.35", as_dict=lambda: {"version": "1.35"})
    sh.update["_rel"] = old
    sh._update_lock = th.Lock()
    got = []
    monkeypatch.setattr(updater, "check", lambda token="": (new, True))
    monkeypatch.setattr(updater, "install_dir", lambda: tmp_path)
    monkeypatch.setattr(updater, "updates_dir", lambda: tmp_path)
    monkeypatch.setattr(updater, "download_parts", lambda rel, d, t, p: (got.append(rel.version), None)[1])
    monkeypatch.setattr(updater, "download", lambda rel, d, t, p: (_ for _ in ()).throw(updater.UpdateError("stop here")))
    monkeypatch.setattr("psrelay.core.secrets.load_token", lambda: "")
    done = th.Event()
    real_set = sh._set_update
    sh._set_update = lambda **kw: (real_set(**kw), kw.get("status") == "error" and done.set())
    from psrelay.ui.app import Shell
    Shell.install_update(sh)
    assert done.wait(5)
    assert got == ["1.35"]


def test_settings_save_keeps_every_stream_setting(tmp_path, monkeypatch):
    """v1.36's Picture fit / colour / FSR options were dropped by a hand-written field list."""
    from dataclasses import asdict
    from psrelay.core.config import AppConfig, StreamSettings
    from psrelay.ui.app import Api
    sh = SimpleNamespace(cfg=AppConfig())
    monkeypatch.setattr(sh.cfg, "save", lambda: None)
    api = Api.__new__(Api)
    api._shell = sh
    want = dict(fit="stretch", color="vivid", fsr_sharpness=1.0, fsr_denoise=False, volume=40,
                resolution=720, upscale="fsr", present="immediate")
    r = api.save_settings({"stream": want})
    assert r.get("ok", True) is not False
    got = asdict(sh.cfg.stream)
    assert {k: got[k] for k in want} == want
    # every field the dataclass has survives a save that doesn't mention it
    before = asdict(sh.cfg.stream)
    api.save_settings({"stream": {"bitrate_mbps": 35}})
    after = asdict(sh.cfg.stream)
    assert {k: v for k, v in after.items() if k != "bitrate_mbps"} == {k: v for k, v in before.items() if k != "bitrate_mbps"}
    assert set(asdict(StreamSettings())) == set(got)


def test_restore_defaults_covers_every_stream_setting(monkeypatch):
    from dataclasses import asdict
    from psrelay.core.config import AppConfig, StreamSettings, WatchdogSettings
    from psrelay.ui.app import Api
    sh = SimpleNamespace(cfg=AppConfig())
    monkeypatch.setattr(sh.cfg, "save", lambda: None)
    sh.cfg.stream.fit, sh.cfg.stream.color, sh.cfg.stream.fsr_denoise, sh.cfg.stream.volume = "stretch", "vivid", False, 30
    sh.cfg.watchdog.stall_timeout_s = 9
    api = Api.__new__(Api)
    api._shell = sh
    assert api.restore_defaults()["ok"]
    assert asdict(sh.cfg.stream) == asdict(StreamSettings().normalised())
    assert asdict(sh.cfg.watchdog) == asdict(WatchdogSettings().normalised())


def test_second_install_press_doesnt_start_another_download(tmp_path, monkeypatch):
    import threading as th
    from psrelay.core import updater
    from psrelay.ui.app import Shell
    sh, _, _ = _cc_shell(tmp_path, monkeypatch)
    sh.session = None
    sh.update = {"_rel": SimpleNamespace(version="9.9", as_dict=lambda: {})}
    sh._update_lock = th.Lock()
    sh._push = lambda w, p: None
    monkeypatch.setattr(updater, "install_dir", lambda: tmp_path)
    started = []
    monkeypatch.setattr(th, "Thread", lambda target, **k: SimpleNamespace(start=lambda: started.append(target)))
    Shell.install_update(sh)
    Shell.install_update(sh)          # pressed again while the first is running
    assert len(started) == 1


def test_parts_without_checksums_are_refused(monkeypatch, tmp_path):
    import io, json
    import pytest
    from psrelay.core import updater
    rel = SimpleNamespace(manifest_api_url="m", assets={"a.zip": ("u", 1)})
    bad = {"app": {"asset": "a.zip", "size": 1}, "components": {}}
    monkeypatch.setattr(updater, "_open", lambda *a, **k: io.BytesIO(json.dumps(bad).encode()))
    with pytest.raises(updater.UpdateError):
        updater.download_parts(rel, tmp_path)


def test_holding_ps_during_a_stream_doesnt_open_the_control_center(tmp_path, monkeypatch):
    sh, sent, _ = _cc_shell(tmp_path, monkeypatch)
    sh.overlay_open = False
    sh._on_action("ps_long")
    assert sent == []   # only Options opens it (the engine sees that itself)
