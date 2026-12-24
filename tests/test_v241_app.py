"""v2.41: the refinements the user picked, on the Python side."""
import hashlib
import http.client
import json
import os
import re
import time
from pathlib import Path

import pytest

from psrelay.core import desktop, updater
from psrelay.core.config import AppConfig

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "psrelay/ui/web/app.js").read_text(encoding="utf-8")


# ---- an update download that carries on --------------------------------------
class Server:
    """Serves one file, dropping the line after `cuts` bytes, once per entry."""

    def __init__(self, data, cuts=(), ranges=True):
        self.data, self.cuts, self.ranges, self.starts = data, list(cuts), ranges, []

    def open(self, url, token, accept, timeout=15, start=0):
        self.starts.append(start)
        whole = start if self.ranges else 0
        return Reply(self.data[whole:], self.cuts.pop(0) if self.cuts else None, 206 if whole else 200)


class Reply:
    def __init__(self, data, cut, status):
        self.data, self.cut, self.status, self.at = data, cut, status, 0
        self.headers = {"Content-Length": str(len(data))}

    def read(self, n=-1):
        n = min(n, 1000)
        if self.cut is not None and self.at >= self.cut:
            raise http.client.IncompleteRead(b"")
        out = self.data[self.at:self.at + n]
        self.at += len(out)
        return out

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


DATA = os.urandom(20_000)
SHA = hashlib.sha256(DATA).hexdigest()


def fetch(monkeypatch, server, folder, data=DATA, sha=SHA, url="u1"):
    monkeypatch.setattr(updater, "_open", server.open)
    monkeypatch.setattr(updater.time, "sleep", lambda s: None)
    got = []
    path = updater._get(url, folder / "app.zip", "", len(data), sha, got.append)
    return path, got


def test_a_dropped_download_carries_on(tmp_path, monkeypatch):
    s = Server(DATA, cuts=[7000, 5000])
    path, got = fetch(monkeypatch, s, tmp_path)
    assert path.read_bytes() == DATA and s.starts == [0, 7000, 12000]
    assert sum(got) == len(DATA)  # the bar never counts a byte twice


def test_a_server_that_starts_again_is_fine(tmp_path, monkeypatch):
    path, got = fetch(monkeypatch, Server(DATA, cuts=[7000], ranges=False), tmp_path)
    assert path.read_bytes() == DATA and sum(got) == len(DATA)


def test_the_next_try_carries_on_too(tmp_path, monkeypatch):
    tries = len(updater.RETRY_S) + 1
    with pytest.raises(updater.UpdateError, match="carries on"):
        fetch(monkeypatch, Server(DATA, cuts=[9000] + [0] * tries), tmp_path)
    updater.clear_downloads(tmp_path)  # PSRelay was closed and opened again
    s = Server(DATA)
    path, _ = fetch(monkeypatch, s, tmp_path)
    assert path.read_bytes() == DATA and s.starts == [9000]


def test_another_releases_part_never_mixes_in(tmp_path, monkeypatch):
    with pytest.raises(updater.UpdateError):
        fetch(monkeypatch, Server(DATA, cuts=[9000] + [0] * 9), tmp_path)
    s = Server(DATA)
    fetch(monkeypatch, s, tmp_path, url="u2")
    assert s.starts == [0]


def test_a_damaged_part_is_refused_and_dropped(tmp_path, monkeypatch):
    with pytest.raises(updater.UpdateError, match="checksum"):
        fetch(monkeypatch, Server(DATA), tmp_path, sha="0" * 64)
    assert not list(tmp_path.iterdir())


def test_old_parts_are_cleared(tmp_path):
    p = tmp_path / "app.zip.0123456789.part"
    p.write_bytes(b"x")
    updater.clear_downloads(tmp_path)
    assert p.exists()
    old = time.time() - 8 * 86400
    os.utime(p, (old, old))
    updater.clear_downloads(tmp_path)
    assert not p.exists()


def test_the_range_is_asked_for(monkeypatch):
    class Op:
        def open(self, req, timeout=0):
            self.req = req
            return "ok"

    op = Op()
    monkeypatch.setattr(updater, "_opener", op)
    updater._open("https://api.github.com/x", "", "application/octet-stream", start=500)
    assert op.req.get_header("Range") == "bytes=500-"


# ---- the window --------------------------------------------------------------
def test_the_windows_place_survives_a_restart_and_rejects_junk(tmp_path):
    good = [-1200, 40, 200, 900, 1]
    assert desktop.clean_place(good) == good
    for bad in (None, "x", [1, 2, 3], [0, 0, 100, 100, 0], [0, 0, 1e9, 900, 0], [0, 0, 10**9, 900, 0], [0, 0, True, 900, 0]):
        assert desktop.clean_place(bad) == []
    p = tmp_path / "config.json"
    for saved, want in ((good, good), ([0, 0, 1, 1, 0], []), ("junk", [])):
        p.write_text(json.dumps({"window_place": saved}))
        assert AppConfig.load(p).window_place == want


def test_only_psrelays_own_windows_are_raised():
    assert desktop.window_kind("WindowsForms10.Window.8.app.0.1", "PSRelay") == "app"
    assert desktop.window_kind("PSRelayStream", "PSRelay Stream") == "stream"
    assert desktop.window_kind("CabinetWClass", "PSRelay") is None  # a folder with that name
    assert desktop.window_kind("Chrome_WidgetWin_1", "PSRelay") is None


def test_hdr_from_windows_flags():
    assert desktop.hdr_of([]) == desktop.hdr_of([0]) == "none"
    assert desktop.hdr_of([0, 1]) == "off"
    assert desktop.hdr_of([1, 3]) == "on"
    assert desktop.hdr_of([7]) == "off"  # only automatic colour management


@pytest.mark.skipif(os.name != "nt", reason="asks Windows")
def test_windows_answers():
    assert desktop.clock24() in (True, False)
    assert desktop.hdr_state() in ("on", "off", "none", None)
    assert desktop.claim("Local\\PSRelay.Test")


# ---- the page ----------------------------------------------------------------
def test_restore_defaults_can_be_undone():
    body = APP[APP.index("async function resetDefaults()"):APP.index("function askConfirm(")]
    assert "undo = { all: { stream: { ...old.stream }, watchdog: { ...old.watchdog } }" in body


def test_one_clock_everywhere():
    for f in ("app.js", "guides.js", "streams.js"):
        assert "toLocaleTimeString" not in (ROOT / "psrelay/ui/web" / f).read_text(encoding="utf-8"), f


def test_a_ps5_is_a_ps5():
    for f in ("app.js", "guides.js", "index.html"):
        text = (ROOT / "psrelay/ui/web" / f).read_text(encoding="utf-8")
        assert not re.search(r"\b(the|your|a|this) consoles?\b(?! owner)", re.sub(r"^\s*//.*$|// .*$|<!--.*?-->|, like a console", "", text, flags=re.M)), f
