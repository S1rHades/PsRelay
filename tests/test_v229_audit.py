"""v2.29: the bugs found by reading the whole code (23 Dec)."""

import http.client
import io
import json
import re
import shutil
import subprocess
import sys
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from psrelay.core import config, psn, runner, updater
from psrelay.core.config import AppConfig, Console, WatchdogSettings
from psrelay.core.watchdog import State, Status, Watchdog

ROOT = Path(__file__).resolve().parent.parent


def _session(tmp_path, monkeypatch, events=None, **console):
    monkeypatch.setattr(config, "app_dir", lambda: tmp_path)
    cfg = AppConfig()
    cfg.stream.bitrate_mbps = 40
    c = Console("PS5", "192.168.1.20", "PS5-1", **console)
    cfg.consoles = [c]
    s = runner.StreamSession(cfg, c, (events if events is not None else []).append)
    monkeypatch.setattr(s, "_save_quietly", lambda: None)
    return s, c


# ---- auto bitrate ----------------------------------------------------------
def test_one_stream_raises_the_learned_bitrate_once(tmp_path, monkeypatch):
    # The stream ends, then PSRelay is closed: both say STOPPED.
    s, c = _session(tmp_path, monkeypatch, auto_home_mbps=20)
    assert s._stream().bitrate_mbps == 20
    s.report.first_frame = 1.0
    monkeypatch.setattr(s.report, "summary", lambda: {"played_s": 120, "reconnects": 0})
    s._on_watchdog(Status(state=State.STREAMING))
    s._on_watchdog(Status(state=State.STOPPED, reason="Stream ended"))
    assert c.auto_home_mbps == 25
    s._on_watchdog(Status(state=State.STOPPED, reason="Stream ended"))
    assert c.auto_home_mbps == 25


def test_a_very_long_stream_still_knows_where_its_last_run_began():
    from psrelay.core.report import StreamReport

    r = StreamReport({})
    line = "STATS fps=30.0 mbps=9.1 loss=0.0000 lost=0 net_lost=0"
    for _ in range(8640):
        r.feed_line(line)
    r.feed_line("READY decode=hw")
    for _ in range(5):
        r.feed_line(line)
    assert len(r.stats[r.run_start:]) == 5


# ---- connecting and reconnecting -------------------------------------------
def test_a_reconnect_survives_a_moment_without_internet():
    clock = SimpleNamespace(t=0.0)
    calls = []

    class Engine:
        video_started = True
        exact_video_signal = True

        def __init__(self, code=None):
            self.code = code

        def poll(self):
            return self.code

        def inbound_bytes(self):
            return None

        def is_hung(self):
            return False

    first = Engine()

    def launch():
        calls.append(clock.t)
        if len(calls) == 1:
            return first
        if len(calls) == 2:
            raise psn.PSNError("Couldn't reach Sony's servers", transient=True)
        return Engine()

    wd = Watchdog(WatchdogSettings(), launch, lambda h: None, clock=lambda: clock.t, video_signal_only=True)
    wd.start()
    wd.tick()
    assert wd.status.state == State.STREAMING
    first.code = 2  # the drop
    for _ in range(120):
        clock.t += 0.5
        wd.tick()
    assert len(calls) == 3 and wd.status.state == State.STREAMING


def test_a_missing_engine_or_a_refused_sign_in_still_ends_it_at_once():
    for error in (FileNotFoundError("gone"), psn.PSNError("Sony refused the sign-in (400).")):
        def launch(e=error):
            raise e

        wd = Watchdog(WatchdogSettings(), launch, lambda h: None)
        wd.start()
        assert wd.status.state == State.FAILED


def test_an_unexpected_error_while_connecting_reaches_the_screen(tmp_path, monkeypatch):
    events = []
    s, _ = _session(tmp_path, monkeypatch, events)

    def boom():
        raise RuntimeError("odd")

    monkeypatch.setattr(s, "_start", boom)
    s._start_guarded()
    assert [e["state"] for e in events if e.get("type") == "watchdog"] == ["failed"]
    assert not s._connecting


class _Answer(io.BytesIO):
    headers: dict = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _CutShort(_Answer):
    def read(self, *a):
        raise http.client.IncompleteRead(b"")


@pytest.mark.parametrize("answer", [lambda: _Answer(b"<html>hotel Wi-Fi</html>"), lambda: _CutShort()])
def test_a_broken_answer_is_an_error_message_not_a_crash(monkeypatch, answer):
    monkeypatch.setattr(psn.time, "sleep", lambda s: None)
    monkeypatch.setattr(psn.urllib.request, "urlopen", lambda *a, **k: answer())
    with pytest.raises(psn.PSNError) as e:
        psn.refresh("r")
    assert e.value.transient
    monkeypatch.setattr(updater, "_open", lambda *a, **k: answer())
    with pytest.raises(updater.UpdateError):
        updater.check()


def test_a_refused_sign_in_is_not_transient_but_a_busy_server_is(monkeypatch):
    monkeypatch.setattr(psn.time, "sleep", lambda s: None)
    for code, transient in ((400, False), (503, True), (429, True)):
        def answer(req, timeout=0, code=code):
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(b"{}"))

        monkeypatch.setattr(psn.urllib.request, "urlopen", answer)
        with pytest.raises(psn.PSNError) as e:
            psn.refresh("r")
        assert e.value.transient is transient, code


def test_signing_out_wins_over_a_refresh_in_flight(tmp_path, monkeypatch):
    monkeypatch.setattr(psn, "app_dir", lambda: tmp_path)
    acc = psn.Account(online_id="a", account_id="b", user_id="1", refresh_token="r", signed_in_at=0, auth_token="", expires_at=0)
    psn.save(acc)

    def refresh(token):
        psn.sign_out()  # pressed while Sony is answering
        return {"access_token": "new", "expires_in": 3600}

    monkeypatch.setattr(psn, "refresh", refresh)
    with pytest.raises(psn.PSNError, match="signed out"):
        psn.ensure_fresh(acc)  # so the caller doesn't fetch that account's games either
    assert psn.load() is None


def test_signing_out_wins_over_a_refresh_waiting_for_another(tmp_path, monkeypatch):
    monkeypatch.setattr(psn, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(psn, "refresh", lambda token: {"access_token": "new", "expires_in": 3600})
    acc = psn.Account(online_id="a", account_id="b", user_id="1", refresh_token="r", signed_in_at=0, auth_token="", expires_at=0)
    psn.save(acc)

    class Busy:  # signed out while the other refresh still holds the lock
        def __enter__(self):
            psn.sign_out()

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(psn, "_REFRESH_LOCK", Busy())
    with pytest.raises(psn.PSNError, match="signed out"):
        psn.ensure_fresh(acc)
    assert psn.load() is None


# ---- settings ----------------------------------------------------------------
def test_a_settings_file_that_isnt_text_doesnt_stop_the_app(tmp_path):
    p = tmp_path / "config.json"
    p.write_bytes(b"\xff\xfe\x00garbage")
    cfg = AppConfig.load(p)
    assert cfg.load_problem and list(tmp_path.glob("config.bad-*.json"))


def test_a_locked_settings_file_is_kept_before_it_is_replaced(tmp_path, monkeypatch):
    p = tmp_path / "config.json"
    good = AppConfig()
    good.consoles = [Console("PS5", "192.168.1.20", "PS5-1")]
    good.save(p)
    real = Path.read_bytes

    def locked(self, *a, **k):
        if self == p:
            raise PermissionError(13, "in use")
        return real(self, *a, **k)

    monkeypatch.setattr(config, "READ_RETRY_S", 0)
    monkeypatch.setattr(Path, "read_bytes", locked)
    cfg = AppConfig.load(p)
    monkeypatch.setattr(Path, "read_bytes", real)
    assert "config.bad" in cfg.load_problem and not cfg.consoles
    cfg.save(p)
    kept = list(tmp_path.glob("config.bad-*.json"))
    assert len(kept) == 1 and json.loads(kept[0].read_text("utf-8"))["consoles"]
    cfg.save(p)
    assert len(list(tmp_path.glob("config.bad-*.json"))) == 1  # once


def test_two_saves_at_once_cant_write_the_older_settings_last(tmp_path, monkeypatch):
    cfg = AppConfig()
    held = []
    data = AppConfig._data
    monkeypatch.setattr(AppConfig, "_data", lambda self: held.append(config._SAVE_LOCK.locked()) or data(self))
    cfg.save(tmp_path / "config.json")
    assert held == [True]


# ---- Windows tools in other languages -------------------------------------------
@pytest.mark.skipif(sys.platform == "win32", reason="runs a shell script")
def test_a_tool_whose_words_cant_be_decoded_is_still_read(tmp_path):
    from psrelay.core import chiaki

    exe = tmp_path / "chiaki"
    exe.write_bytes(b"#!/bin/sh\nprintf 'Host: PS5\\n\\201\\377\\n'\n")
    exe.chmod(0o755)
    assert "PS5" in chiaki.list_registered(exe)


def test_every_tool_is_read_with_errors_replaced():
    for f in (ROOT / "psrelay").rglob("*.py"):
        for call in re.findall(r"subprocess\.(?:run|Popen)\((?:[^()]|\([^()]*\))*\)", f.read_text("utf-8")):
            if "text=True" in call:
                assert "errors=" in call, f"{f.name}: {call[:80]}"


# ---- while streaming ----------------------------------------------------------
def test_the_hang_check_never_lists_every_process(monkeypatch):
    from psrelay.core import probes

    asked = []
    monkeypatch.setattr(probes.sys, "platform", "win32")
    monkeypatch.setattr(probes, "_windows_for_pids", lambda pids: asked.append(pids) or [])
    if probes.psutil is not None:
        monkeypatch.setattr(probes.psutil.Process, "children", lambda *a, **k: pytest.fail("listed every process"))
    assert probes.ProcessProbe(4242424).is_hung() is False  # and a process that has already gone is no error
    assert asked == [{4242424}]


def test_the_summary_is_shown_before_the_logs_are_packed(monkeypatch):
    from psrelay.core import report
    from psrelay.ui import app

    order = []
    summary = {"played": True, "played_s": 60, "fps_avg": 30, "mbps_avg": 10, "reconnects": 0, "grade": "A", "ending": {"title": "x"}}
    sh = app.Shell.__new__(app.Shell)
    sh.main = None
    sh.session = SimpleNamespace(report=SimpleNamespace(summary=lambda: summary))
    monkeypatch.setattr(report, "save", lambda s: None)
    monkeypatch.setattr(sh, "_upload_logs", lambda s, x: order.append("logs"), raising=False)
    monkeypatch.setattr(sh, "_push", lambda w, e: order.append(e["type"]), raising=False)
    sh._debrief()
    assert order == ["debrief", "logs"]


# ---- updates --------------------------------------------------------------------
def test_old_update_downloads_are_deleted(tmp_path):
    for n in ("PSRelay-v2.25-app.zip", "engine-abc.zip", "PSRelay-v2.24-win64.zip", "engine-abc.zip.part"):
        (tmp_path / n).write_bytes(b"x")
    (tmp_path / "staging").mkdir()
    (tmp_path / "update.log").write_text("log")
    (tmp_path / updater.MARKER).write_text("{}")
    updater.clear_downloads(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [updater.MARKER, "staging", "update.log"]
    updater.clear_downloads(tmp_path / "none")  # nothing there: no error


# ---- the game row -----------------------------------------------------------------
def test_signing_out_forgets_that_accounts_games(tmp_path):
    from psrelay.core.library import Library

    title = {"npCommunicationId": "A", "trophyTitleName": "Game", "trophyTitlePlatform": "PS5"}
    lib = Library(tmp_path, fetch=lambda url, tok: {"trophyTitles": [title]})
    lib.note_running("PS5", "PPSA1", "Seen here")
    lib.refresh("t")
    assert lib.row("PS5", True, with_art=False)["source"] == "psn"
    lib.forget_account()
    assert [g["name"] for g in lib.row("PS5", False, with_art=False)["games"]] == ["Seen here"]
    assert not Library(tmp_path).data["games"] and lib.stale()

    def late(url, tok):
        lib.forget_account()  # signed out while PSN was answering
        return {"trophyTitles": [title]}

    lib._fetch = late
    lib.refresh("t")
    assert not lib.data["games"]


# ---- the page ------------------------------------------------------------------------
@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_setting_changed_while_another_saves_is_kept(tmp_path):
    js = (ROOT / "psrelay/ui/web/app.js").read_text("utf-8")
    save = re.search(r"  let saveTimer = 0.*?\n  }\n", js, re.S).group(0)
    t = tmp_path / "t.mjs"
    t.write_text("""
const S = { cfg: { stream: { fps: 30, codec: "h264" }, watchdog: {} } };
const NAV = { top: () => null }, toast = () => {};
const sent = [], waiting = [];
const api = { save_settings: (d) => { sent.push(JSON.parse(JSON.stringify(d))); return new Promise((r) => waiting.push(() => r({ ok: true, config: JSON.parse(JSON.stringify({ stream: d.stream, watchdog: d.watchdog })) }))); } };
const later = (ms) => new Promise((r) => setTimeout(r, ms));
""" + save + """
save({ accent: "red" });
save(); // straight after: the colour must still be sent
await later(400);
S.cfg.stream.fps = 60; save(); // while the first save is under way
waiting[0](); await later(0);
await later(400);
waiting[1](); await later(0);
console.log(JSON.stringify({ sent, fps: S.cfg.stream.fps }));
""", "utf-8")
    out = json.loads(subprocess.run(["node", str(t)], capture_output=True, text=True, check=True).stdout)
    assert out["sent"][0]["accent"] == "red"
    assert out["sent"][1]["stream"]["fps"] == 60 and out["fps"] == 60


def test_a_connect_call_that_breaks_leaves_the_connecting_screen():
    js = (ROOT / "psrelay/ui/web/app.js").read_text("utf-8")
    call = js[js.index("    api.connect(index,"):]
    assert ".catch(" in call[:call.index("\n  }")]


# ---- Android TV ------------------------------------------------------------------------
def test_the_tvs_sound_decoder_always_lets_go_of_its_lock():
    # A frame it had no room for returned with the lock held; ending the
    # stream then waited for that lock forever.
    c = (ROOT / "android/app/src/main/cpp/audio-decoder.c").read_text("utf-8")
    f = c[c.rindex("static void android_chiaki_audio_decoder_frame("):]
    body = f[f.index("chiaki_mutex_lock"):f.index("beach:")]
    assert "return;" not in body
