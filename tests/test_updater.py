import hashlib
import io
import zipfile

import pytest

from psrelay.core import secrets, updater


def release_json(tag="v1.1", with_sha=True, prerelease=False):
    assets = [{"name": f"PSRelay-{tag}-win64.zip", "url": "https://api.github.com/repos/x/y/releases/assets/1", "size": 123}]
    if with_sha:
        assets.append({"name": f"PSRelay-{tag}-win64.zip.sha256", "url": "https://api.github.com/repos/x/y/releases/assets/2", "size": 80})
    assets.append({"name": "source.tar.gz", "url": "u", "size": 1})
    return {"tag_name": tag, "body": "## notes", "html_url": "https://github.com/x/y/releases/tag/" + tag, "prerelease": prerelease, "assets": assets}


def test_version_compare():
    assert updater.is_newer("v1.1", "1.0")
    assert updater.is_newer("v1.10", "1.9")  # numeric, not string, comparison
    assert not updater.is_newer("v1.0", "1.0")
    assert not updater.is_newer("v0.9", "1.0")
    assert not updater.is_newer("nightly", "1.0")


def test_parse_release_picks_zip_and_checksum():
    rel = updater.parse_release(release_json())
    assert rel.version == "1.1" and rel.asset_name == "PSRelay-v1.1-win64.zip"
    assert rel.sha256_api_url.endswith("/2") and rel.asset_size == 123
    assert updater.parse_release(release_json(prerelease=True)) is None
    assert updater.parse_release({"tag_name": "v1.1", "assets": []}) is None


def make_zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_stage_finds_exe_and_rejects_bad_archives(tmp_path):
    good = tmp_path / "good.zip"
    good.write_bytes(make_zip({"PSRelay/PSRelay.exe": "x", "PSRelay/_internal/a.dll": "y"}))
    assert updater.stage(good, tmp_path / "s1").name == "PSRelay"

    evil = tmp_path / "evil.zip"
    evil.write_bytes(make_zip({"../../escape.txt": "x", "PSRelay/PSRelay.exe": "x"}))
    with pytest.raises(updater.UpdateError, match="unsafe"):
        updater.stage(evil, tmp_path / "s2")

    empty = tmp_path / "empty.zip"
    empty.write_bytes(make_zip({"readme.txt": "x"}))
    with pytest.raises(updater.UpdateError, match="PSRelay.exe"):
        updater.stage(empty, tmp_path / "s3")


class FakeResp(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def test_download_verifies_checksum(tmp_path, monkeypatch):
    payload = make_zip({"PSRelay/PSRelay.exe": "x"})
    good_sha = hashlib.sha256(payload).hexdigest()
    rel = updater.parse_release(release_json())
    rel.asset_size = len(payload)

    def fake_open(sha):
        def _open(url, token, accept, timeout=15):
            return FakeResp(payload if url.endswith("/1") else f"{sha}  file.zip".encode())
        return _open

    monkeypatch.setattr(updater, "_open", fake_open(good_sha))
    seen = []
    path = updater.download(rel, tmp_path, progress=seen.append)
    assert path.read_bytes() == payload and seen[-1] == 1.0

    monkeypatch.setattr(updater, "_open", fake_open("0" * 64))
    with pytest.raises(updater.UpdateError, match="checksum"):
        updater.download(rel, tmp_path / "bad")
    assert not (tmp_path / "bad" / rel.asset_name).exists()

    # An empty .sha256 file: refused, not an IndexError (app audit 18 Dec, 10).
    monkeypatch.setattr(updater, "_open", lambda url, token, accept, timeout=15: FakeResp(payload if url.endswith("/1") else b""))
    with pytest.raises(updater.UpdateError, match="checksum"):
        updater.download(rel, tmp_path / "empty")


def test_redirect_drops_token_on_other_host():
    import urllib.request

    h = updater._DropAuthOnRedirect()
    req = updater._request("https://api.github.com/repos/x/y/releases/assets/1", "secret", "application/octet-stream")
    same = h.redirect_request(req, None, 302, "Found", {}, "https://api.github.com/other")
    other = h.redirect_request(req, None, 302, "Found", {}, "https://objects.githubusercontent.com/blob?sig=1")
    assert same.get_header("Authorization") == "Bearer secret"
    assert other.get_header("Authorization") is None
    assert isinstance(other, urllib.request.Request)


def test_swap_script_has_rollback_and_quotes_paths(tmp_path):
    install = tmp_path / "Bob's Apps" / "PSRelay"
    s = updater.build_swap_script(4242, install, tmp_path / "staging" / "PSRelay", tmp_path / "update.log")
    assert "Bob''s Apps" in s  # PowerShell single-quote escaping
    assert "WaitForExit" in s and "4242" in s
    assert "rolling back" in s and "chiaki-ng" in s
    assert s.rstrip().endswith("-WorkingDirectory (Split-Path -Parent $log)")


def test_apply_refuses_from_source(tmp_path):
    with pytest.raises(updater.UpdateError, match="source"):
        updater.apply(tmp_path, tmp_path)


def test_token_roundtrip(tmp_path):
    p = tmp_path / "tok.bin"
    assert secrets.load_token(p) == ""
    secrets.save_token("  github_pat_abc  ", p)
    assert secrets.load_token(p) == "github_pat_abc"
    assert b"github_pat_abc" not in p.read_bytes()
    secrets.clear_token(p)
    assert secrets.load_token(p) == ""


def test_update_result_marker(tmp_path):
    assert updater.read_result(tmp_path) is None
    updater.write_marker(tmp_path, "1.1")
    ok = updater.read_result(tmp_path, current="1.1")
    assert ok["ok"] and ok["to"] == "1.1"
    assert updater.read_result(tmp_path) is None  # reported once
    updater.write_marker(tmp_path, "1.1")
    assert updater.read_result(tmp_path, current="1.0")["ok"] is False


def test_result_from_v1_0_log_is_reported_once(tmp_path):
    (tmp_path / "update.log").write_text("2026-11-27 10:00:00Z waiting\n2026-11-27 10:00:01Z update installed\n")
    res = updater.read_result(tmp_path, current="1.1")
    assert res["ok"] and res["to"] == "1.1"
    assert updater.read_result(tmp_path, current="1.1") is None
    (tmp_path / "update.log").write_text("x update failed: boom\n")
    import os
    os.utime(tmp_path / "update.log", ns=(1, 10**18))
    assert updater.read_result(tmp_path, current="1.1")["ok"] is False


def test_swap_script_never_stands_in_install_folder(tmp_path):
    install = tmp_path / "PSRelay"
    upd = tmp_path / "updates"
    s = updater.build_swap_script(1, install, upd / "staging" / "PSRelay", upd / "update.log")
    first_cmd = s.index("Set-Location")
    assert first_cmd < s.index("Rename-Item")  # leaves before renaming
    assert "Set-Location -LiteralPath (Split-Path -Parent $log)" in s
    assert "-le 30" in s  # rename is retried while helpers exit
    assert "-WorkingDirectory $install" not in s  # relaunched PSRelay doesn't lock it either


def test_apply_starts_helper_outside_install_folder(tmp_path, monkeypatch):
    install = tmp_path / "PSRelay"
    install.mkdir()
    upd = tmp_path / "updates"
    upd.mkdir()
    calls = {}
    monkeypatch.setattr(updater, "install_dir", lambda: install)
    monkeypatch.setattr(updater.sys, "platform", "win32")
    monkeypatch.setattr(updater.subprocess, "Popen", lambda *a, **k: calls.update(k) or None)
    monkeypatch.setattr(updater, "first_run", lambda *a: None)
    updater.apply(tmp_path / "staging", upd)
    assert calls["cwd"] == str(upd)
    assert not calls["cwd"].startswith(str(install))


def test_refused_token_falls_back_to_anonymous(monkeypatch):
    """v1.72 kept a saved token GitHub refused, so it never saw v1.73/v1.74.
    The repository is public: a refused token must not block the check."""
    import io
    import urllib.error

    seen = []

    class Op:
        def open(self, req, timeout=15):
            auth = req.get_header("Authorization")
            seen.append(auth)
            if auth:
                raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b""))
            return io.BytesIO(b"ok")

    monkeypatch.setattr(updater, "_opener", Op())
    assert updater._open(updater.API, "expired", "application/json").read() == b"ok"
    assert seen == ["Bearer expired", None]


def test_refused_token_still_reports_when_anonymous_fails_too(monkeypatch):
    import io
    import urllib.error

    class Op:
        def open(self, req, timeout=15):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))

    monkeypatch.setattr(updater, "_opener", Op())
    with pytest.raises(updater.UpdateError, match="refused the saved token"):
        updater._open(updater.API, "tok", "application/json")


def test_blocked_github_server_falls_back_to_another(monkeypatch):
    """6 Dec: the provider dropped 140.82.121.x (what DNS gave for
    api.github.com) while other GitHub servers connected."""
    monkeypatch.setattr(updater, "_working_ip", {})
    tried = []

    def create(addr, timeout, src=None):
        tried.append(addr[0])
        if addr[0] in ("api.github.com", "10.0.0.1"):
            raise TimeoutError("timed out")
        return "sock-" + addr[0]

    class S(str):
        def settimeout(self, t):
            pass

    def create2(addr, timeout, src=None):
        return S(create(addr, timeout, src))

    sock = updater.connect_github("api.github.com", 443, 15, create=create2, fallbacks=("10.0.0.1", "10.0.0.2"))
    assert sock == "sock-10.0.0.2"
    assert tried == ["api.github.com", "10.0.0.1", "10.0.0.2"]
    # The next request goes straight to the server that answered.
    tried.clear()
    updater.connect_github("api.github.com", 443, 15, create=create2, fallbacks=("10.0.0.1", "10.0.0.2"))
    assert tried == ["10.0.0.2"]


def test_other_hosts_and_unreachable_github_are_unchanged(monkeypatch):
    monkeypatch.setattr(updater, "_working_ip", {})
    tried = []

    def create(addr, timeout, src=None):
        tried.append(addr[0])
        raise OSError("down")

    with pytest.raises(OSError):
        updater.connect_github("release-assets.githubusercontent.com", 443, 15, create=create, fallbacks=("10.0.0.1",))
    assert tried == ["release-assets.githubusercontent.com"]
    tried.clear()
    with pytest.raises(OSError):
        updater.connect_github("github.com", 443, 15, create=create, fallbacks=("10.0.0.1",))
    assert tried == ["github.com", "10.0.0.1"]


def test_opener_uses_the_fallback_connection():
    assert any(isinstance(h, updater._GitHubHTTPSHandler) for h in updater._opener.handlers)


def test_fallbacks_match_the_host():
    # API front ends end in .5/.6, the website's in .3/.4.
    assert all(ip.rsplit(".", 1)[1] in ("5", "6") for ip in updater.FALLBACK_IPS["api.github.com"])
    assert all(ip.rsplit(".", 1)[1] in ("3", "4") for ip in updater.FALLBACK_IPS["github.com"])
