"""v1.87: stream logs go to the private logs repository by themselves."""

import gzip
import importlib.util
import json
import threading
import time
from pathlib import Path

import pytest

from psrelay.core import logupload


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(logupload, "app_dir", lambda: tmp_path)
    (tmp_path / "logs").mkdir()
    return tmp_path


def test_token_obfuscation_round_trips_and_matches_the_build_script():
    spec = importlib.util.spec_from_file_location("wlk", Path(__file__).parent.parent / "scripts" / "write_logs_key.py")
    wlk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wlk)
    tok = "github_pat_11ABCDEFG0123456789_abcdefghijklmnopqrstuvwxyz"
    blob = wlk.obfuscate(tok)
    assert tok not in blob and "github_pat" not in blob
    assert logupload.unobfuscate(blob) == tok
    assert wlk.OBF == logupload.OBF


def test_env_token_wins(monkeypatch):
    monkeypatch.setenv("PSRELAY_LOGS_TOKEN", "abc")
    assert logupload.token() == "abc"


def test_device_id_is_random_and_kept(home):
    a = logupload.device_id()
    assert len(a) == 8 and a == logupload.device_id()


def test_bundle_holds_only_this_streams_lines_and_no_secrets(home):
    logs = home / "logs"
    (logs / "psrelay-20261209.log").write_text("before the stream\n", encoding="utf-8")
    (logs / "engine-20261209.log").write_text("old engine run\n", encoding="utf-8")
    m = logupload.mark()
    with open(logs / "psrelay-20261209.log", "a", encoding="utf-8") as f:
        f.write("connect +0.0 s for MyAccount42\n")
    with open(logs / "engine-20261209.log", "a", encoding="utf-8") as f:
        f.write("STATS fps=30 mbps=20\nrefresh_token=abcdef123 user me@example.com\n" + "a1" * 20 + "\n")
    (logs / "chiaki-20261209.log").write_text("a new file\n", encoding="utf-8")
    text = logupload.bundle({"played_s": 60}, m, ["MyAccount42"])
    assert "before the stream" not in text and "old engine run" not in text
    assert "STATS fps=30" in text and "a new file" in text and '"played_s": 60' in text
    assert "abcdef123" not in text and "me@example.com" not in text and "MyAccount42" not in text
    assert "a1" * 20 not in text


def test_enqueue_names_and_gzips_big_bundles(home):
    m = {"t": time.mktime((2026, 12, 9, 13, 5, 7, 0, 0, -1)), "sizes": {}}
    small = logupload.enqueue("hello\n", m, version="1.87")
    big = logupload.enqueue("x" * (logupload.GZIP_OVER + 10), dict(m, t=m["t"] + 1), version="1.87")
    dev = logupload.device_id()
    assert logupload.rel_path(small) == f"{dev}/2026-12-09/130507-windows-v1.87.txt"
    assert logupload.rel_path(big).endswith("130508-windows-v1.87.txt.gz")
    assert gzip.decompress(big.read_bytes()).decode().startswith("xxx")


def test_queue_is_capped_oldest_first(home):
    q = home / "q"
    q.mkdir()
    for i in range(5):
        (q / f"f{i}.txt").write_text("x")
    gone = logupload.trim(q, max_files=3)
    assert [p.name for p in gone] == ["f0.txt", "f1.txt"]


class FakeSend:
    def __init__(self, fail=None):
        self.sent, self.fail = [], fail

    def __call__(self, rel, data, tok):
        if self.fail:
            raise self.fail
        self.sent.append((rel, data, tok))


def _queued(home, n=2):
    q = home / "logs" / logupload.QUEUE_DIR
    q.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (q / f"dev__2026-12-09__10000{i}-windows-v1.87.txt").write_text(f"stream {i}")
    return q


def test_uploader_sends_oldest_first_and_empties_the_queue(home):
    q = _queued(home)
    send = FakeSend()
    up = logupload.Uploader(busy=lambda: False, tok=lambda: "t", send=send)
    assert up.run_once() == "idle"
    assert [r for r, _, _ in send.sent] == ["dev/2026-12-09/100000-windows-v1.87.txt", "dev/2026-12-09/100001-windows-v1.87.txt"]
    assert not list(q.iterdir())


def test_uploader_never_sends_during_a_stream(home):
    q = _queued(home)
    send = FakeSend()
    up = logupload.Uploader(busy=lambda: True, tok=lambda: "t", send=send)
    assert up.run_once() == "busy"
    assert send.sent == [] and len(list(q.iterdir())) == 2


def test_uploader_keeps_files_on_failure_or_without_a_token(home):
    q = _queued(home)
    up = logupload.Uploader(busy=lambda: False, tok=lambda: "t", send=FakeSend(logupload.UploadError("net")))
    assert up.run_once() == "failed"
    assert logupload.Uploader(busy=lambda: False, tok=lambda: "", send=FakeSend()).run_once() == "no-token"
    assert up.__class__(busy=lambda: False, tok=lambda: "t", send=FakeSend(logupload.UploadError("401", retry=False))).run_once() == "refused"
    assert len(list(q.iterdir())) == 2


def test_uploader_thread_waits_for_the_stream_to_end(home):
    _queued(home, 1)
    streaming = threading.Event()
    streaming.set()
    send = FakeSend()
    up = logupload.Uploader(busy=streaming.is_set, tok=lambda: "t", send=send, sleep_s=0.02)
    up.start(delay=0)
    time.sleep(0.2)
    assert send.sent == []
    streaming.clear()
    for _ in range(100):
        if send.sent:
            break
        time.sleep(0.02)
    up.stop()
    assert len(send.sent) == 1


class _Resp:
    def __init__(self):
        self.code = 201

    def read(self):
        return b"{}"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_put_builds_a_contents_api_request():
    seen = {}

    class Opener:
        def open(self, req, timeout):
            seen["url"], seen["method"] = req.full_url, req.get_method()
            seen["auth"] = req.get_header("Authorization")
            seen["body"] = json.loads(req.data)
            return _Resp()

    logupload.put("ab12cd34/2026-12-09/130507-windows-v1.87.txt", b"hi", "tok", opener=Opener())
    assert seen["url"] == "https://api.github.com/repos/S1rHades/PsRelay-logs/contents/ab12cd34/2026-12-09/130507-windows-v1.87.txt"
    assert seen["method"] == "PUT" and seen["auth"] == "Bearer tok"
    assert seen["body"]["content"] == "aGk="


def test_put_treats_an_existing_file_as_sent_and_a_refused_token_as_final():
    import urllib.error

    def opener(code):
        class O:
            def open(self, req, timeout):
                raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
        return O()

    logupload.put("a.txt", b"x", "t", opener=opener(422))
    with pytest.raises(logupload.UploadError) as e:
        logupload.put("a.txt", b"x", "t", opener=opener(401))
    assert not e.value.retry
    with pytest.raises(logupload.UploadError) as e:
        logupload.put("a.txt", b"x", "t", opener=opener(502))
    assert e.value.retry


def test_anonymize_keeps_what_helps_and_drops_who_and_where():
    raw = (r"--- 2026-12-07 00:38:41 C:\Users\Ben\Documents\PSRelay-app\engine.exe sends to 0.0.0.0:9296 "
           "from 192.168.1.20 via 41.100.2.3:5000 cgnat 100.70.1.2 ap aa:bb:cc:dd:ee:ff v6 2001:db8::1 fe80::1c2b:3a4c:5d6e:7f80 "
           "at 12:34:56,123 Living Room PS5 (PS5-123) online_id Player_One v1.86 rtt_ms=92.1 /home/ben/x")
    t = logupload.anonymize(raw, ["Player_One"], ["Living Room PS5", "PS5-123"])
    for gone in ("Ben", "192.168.1.20", "41.100.2.3", "100.70.1.2", "aa:bb:cc", "2001:db8", "fe80", "Living Room", "PS5-123", "Player_One", "/home/ben"):
        assert gone not in t, gone
    for kept in ("0.0.0.0:9296", "[lan-ip]", "[public-ip]:5000", "[cgnat-ip]", "[mac]", "[ipv6]", "12:34:56,123",
                 "2026-12-07 00:38:41", "[console] ([console])", "v1.86", "rtt_ms=92.1", r"C:\Users\[user]\Documents"):
        assert kept in t, kept


def test_bundle_drops_the_console_name_from_the_summary(home):
    m = logupload.mark()
    text = logupload.bundle({"console": "Living Room PS5", "played_s": 5}, m, consoles=["Living Room PS5"])
    assert "Living Room" not in text and '"played_s": 5' in text
