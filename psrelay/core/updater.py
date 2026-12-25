"""In-app updater driven by GitHub Releases.

Flow:
  1. check()    GET /repos/S1rHades/PsRelay/releases/latest and compare its
                tag (v1.X) with our __version__.
  2. download() fetch PSRelay-v1.X-win64.zip and check it against the
                .sha256 file the release workflow publishes beside it.
     Since v1.16 a release also has update parts (scripts/make_parts.py):
     a small app zip and one zip per big component (chiaki-ng, engine), with
     a manifest. download_parts() fetches the app, plus a component only when
     its id differs from the installed one: unchanged components are moved
     over from the current install instead of downloaded again.
  3. stage()    unzip into %LOCALAPPDATA%\\PSRelay\\updates\\staging and make
                sure PSRelay.exe is inside.
  4. apply()    PSRelay can't overwrite its own running .exe, so it writes a
                small PowerShell script, starts it hidden, and quits. The
                script waits for PSRelay to exit, renames the install folder
                to PSRelay.old, moves the new build into place, carries over a
                bundled chiaki-ng folder, relaunches PSRelay, and rolls back to
                the old folder if anything fails.

Your settings live in %APPDATA%\\PSRelay, outside the install folder, so
updates never touch them.

Private repository: GitHub only shows a private repo's releases to
authenticated requests, so a read-only token (see secrets.py) is sent when
one is saved. It is dropped on the redirect to GitHub's download host.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import __version__

REPO = "S1rHades/PsRelay"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
USER_AGENT = f"PSRelay-Updater/{__version__}"
ASSET_RE = re.compile(r"^PSRelay-v\d+\.\d+-win64\.zip$", re.IGNORECASE)


def _log_warning(msg: str, *args) -> None:
    try:
        from .applog import log

        log.warning(msg, *args)
    except Exception:
        pass


class UpdateError(Exception):
    """A failure with a message that can be shown to the user as-is."""


class _Unreachable(UpdateError):
    """GitHub couldn't be reached: worth trying again."""


def parse_version(text: str) -> tuple[int, ...] | None:
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", (text or "").strip())
    return tuple(int(p) for p in m.group(1).split(".")) if m else None


def is_newer(latest: str, current: str = __version__) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return bool(a and b and a > b)


@dataclass
class Release:
    version: str  # "1.1"
    tag: str  # "v1.1"
    notes: str
    asset_name: str
    asset_api_url: str  # API URL; needs Accept: application/octet-stream
    asset_size: int
    sha256_api_url: str | None
    page_url: str
    manifest_api_url: str | None = None
    assets: dict | None = None  # name -> (api url, size)

    def as_dict(self) -> dict:
        return {"version": self.version, "tag": self.tag, "notes": self.notes, "size": self.asset_size, "page": self.page_url}


def parse_release(data: dict) -> Release | None:
    tag = str(data.get("tag_name", ""))
    if data.get("draft") or data.get("prerelease") or not parse_version(tag):
        return None
    assets = data.get("assets") or []
    zips = [a for a in assets if ASSET_RE.match(str(a.get("name", "")))]
    if not zips:
        return None
    z = zips[0]
    sha = next((a for a in assets if a.get("name") == z["name"] + ".sha256"), None)
    return Release(
        version=tag.lstrip("vV"),
        tag=tag,
        notes=str(data.get("body") or "").strip(),
        asset_name=z["name"],
        asset_api_url=z["url"],
        asset_size=int(z.get("size") or 0),
        sha256_api_url=sha["url"] if sha else None,
        page_url=str(data.get("html_url", "")),
        manifest_api_url=next((a["url"] for a in assets if a.get("name") == "manifest.json"), None),
        assets={str(a.get("name")): (a.get("url"), int(a.get("size") or 0)) for a in assets},
    )


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
class _DropAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Asset downloads redirect to a signed URL on another host. Sending the
    GitHub token there would leak it, and the host also rejects the request."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlparse(newurl).hostname != urllib.parse.urlparse(req.full_url).hostname:
            new.remove_header("Authorization")
        return new


# Some internet providers silently drop connections to the GitHub servers
# that DNS hands out (Algérie Télécom drops 140.82.121.x, so v1.72 showed
# "Couldn't reach GitHub" on 6 Dec while other GitHub servers connected).
# When the usual address doesn't answer, try GitHub's other front-end
# servers. The connection still uses the real host name, so TLS checks the
# certificate for api.github.com / github.com exactly as before.
# GitHub serves the API from its .5/.6 front ends and the website from .3/.4.
# Ordered by what answered from the blocked laptop on 6 Dec (the rest are
# GitHub's other front ends; blocking there varied from minute to minute).
FALLBACK_IPS = {
    "api.github.com": ("140.82.112.5", "140.82.114.5", "140.82.113.5", "140.82.112.6", "140.82.114.6", "140.82.113.6", "140.82.116.5", "140.82.116.6"),
    "github.com": ("140.82.112.3", "140.82.112.4", "140.82.116.4", "140.82.114.3", "140.82.114.4", "140.82.113.3", "140.82.113.4", "140.82.116.3"),
}
GITHUB_HOSTS = tuple(FALLBACK_IPS)
FIRST_TRY_S = 6.0  # the usual address; then each fallback in turn
FALLBACK_TRY_S = 3.0
_working_ip: dict[str, str] = {}  # host -> fallback IP that answered this run
_ip_lock = threading.Lock()


def connect_github(host: str, port: int, timeout, source_address=None, *, create=socket.create_connection, fallbacks=None):
    """socket.create_connection, falling back to GitHub's other servers."""
    if host not in GITHUB_HOSTS:
        return create((host, port), timeout, source_address)
    limit = timeout if isinstance(timeout, (int, float)) else None
    with _ip_lock:
        known = _working_ip.get(host)
    if known:
        try:
            return create((known, port), min(limit or FIRST_TRY_S, FIRST_TRY_S), source_address)
        except OSError:
            with _ip_lock:
                _working_ip.pop(host, None)
    try:
        return create((host, port), min(limit or FIRST_TRY_S, FIRST_TRY_S), source_address)
    except OSError as first:
        err = first
    for ip in FALLBACK_IPS[host] if fallbacks is None else fallbacks:
        try:
            sock = create((ip, port), FALLBACK_TRY_S, source_address)
        except OSError as e:
            err = e
            continue
        sock.settimeout(timeout if limit is not None else None)
        with _ip_lock:
            _working_ip[host] = ip
        _log_warning("%s didn't answer (%s); reached it through GitHub's server %s", host, err, ip)
        return sock
    raise err


class _GitHubHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        # Through a proxy, self.host is the proxy: connect to it normally.
        self._create_connection = lambda addr, timeout=None, src=None: connect_github(addr[0], addr[1], timeout, src)


class _GitHubHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        kw = {"context": self._context}
        if hasattr(self, "_check_hostname"):  # Python < 3.12
            kw["check_hostname"] = self._check_hostname
        return self.do_open(_GitHubHTTPSConnection, req, **kw)


_opener = urllib.request.build_opener(_DropAuthOnRedirect, _GitHubHTTPSHandler)


def _request(url: str, token: str, accept: str) -> urllib.request.Request:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept, "X-GitHub-Api-Version": "2022-11-28"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    return req


RETRY_S = (1, 3, 8, 20)  # waits before trying a dropped download again


def _open(url: str, token: str, accept: str, timeout: float = 15, start: int = 0):
    def request(tok: str) -> urllib.request.Request:
        req = _request(url, tok, accept)
        if start:
            req.add_header("Range", f"bytes={start}-")
        return req

    try:
        return _opener.open(request(token), timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404) and token:
            # The repository is public: a saved token that expired or lost
            # access must not block updates (v1.72 couldn't see v1.73/v1.74).
            try:
                r = _opener.open(request(""), timeout=timeout)
            except Exception:
                r = None
            if r is not None:
                _log_warning("GitHub refused the saved update token (%s); checked without it", e.code)
                return r
        if e.code == 404 and not token:
            raise UpdateError(
                "Can't see PSRelay's releases. The GitHub repository is private, so add a read-only "
                "GitHub token in Settings → PSRelay → Update access."
            ) from e
        if e.code in (401, 403, 404) and token:
            raise UpdateError("GitHub refused the saved token. It may have expired or lack 'Contents: read' access.") from e
        raise UpdateError(f"GitHub answered {e.code} {e.reason}.") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        # Say why: v1.72 showed only this line, and nothing was logged.
        why = getattr(e, "reason", None) or e
        _log_warning("Couldn't reach GitHub (%s): %r", url, why)
        raise _Unreachable(f"Couldn't reach GitHub ({why}). Check your internet connection.") from e


def check(token: str = "") -> tuple[Release | None, bool]:
    """Returns (latest release, is it newer than this build)."""
    try:
        with _open(API, token, "application/vnd.github+json") as r:
            data = json.loads(r.read().decode("utf-8"))
    except (ValueError, http.client.HTTPException, OSError) as e:  # a sign-in page of a public Wi-Fi, a cut connection
        _log_warning("GitHub's answer couldn't be read: %r", e)
        raise UpdateError("GitHub's answer couldn't be read. Check your internet connection and try again.") from e
    rel = parse_release(data)
    if rel is None:
        return None, False
    return rel, is_newer(rel.version)


def _get(api_url: str, dest: Path, token: str, size: int, sha: str, progress: Callable[[int], None]) -> Path:
    """Download one file and check it. A dropped line carries on from where it
    stopped (v2.41), a few seconds later or at the next try: what arrived stays
    in a .part file named after its address, so another release's never mixes in."""
    part = dest.with_name(f"{dest.name}.{hashlib.sha256(api_url.encode()).hexdigest()[:10]}.part")
    seen = 0  # bytes told to progress()
    idle = 0  # tries in a row that brought nothing
    while True:
        have = part.stat().st_size if part.exists() else 0
        if size and have > size:
            part.unlink()
            raise UpdateError("The download is bigger than the release says, so it wasn't installed. Try again later.")
        if have > seen:
            progress(have - seen)
            seen = have
        if size and have == size:
            break
        before = have
        try:
            with _open(api_url, token, "application/octet-stream", timeout=60, **({"start": have} if have else {})) as r:
                if have and getattr(r, "status", 200) != 206:  # sent from the beginning again
                    have = 0
                length = int((getattr(r, "headers", None) or {}).get("Content-Length") or 0)
                with open(part, "ab" if have else "wb") as f:
                    while chunk := r.read(256 * 1024):
                        f.write(chunk)
                        have += len(chunk)
                        if have > seen:
                            progress(have - seen)
                            seen = have
            if not size and (not length or have >= length):
                break  # the release doesn't say how big it is
            if have == size:
                break
        except (_Unreachable, http.client.HTTPException, OSError) as e:
            _log_warning("The download stopped at %d of %d bytes: %r", have, size, e)
        idle = 0 if have > before else idle + 1
        if idle >= len(RETRY_S):
            raise UpdateError("The download was incomplete. Try again: it carries on from where it stopped.")
        time.sleep(RETRY_S[idle])
    digest = hashlib.sha256()
    with open(part, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    if digest.hexdigest() != sha.lower():
        part.unlink(missing_ok=True)
        raise UpdateError("The download didn't match its checksum, so it wasn't installed.")
    os.replace(part, dest)
    return dest


def download(rel: Release, dest_dir: Path, token: str = "", progress: Callable[[float], None] | None = None) -> Path:
    if not rel.sha256_api_url:
        raise UpdateError("This release has no checksum, so PSRelay won't install it. Try again later.")
    dest_dir.mkdir(parents=True, exist_ok=True)
    with _open(rel.sha256_api_url, token, "application/octet-stream") as r:
        expected = (r.read().decode("ascii", "replace").split() or [""])[0].lower()  # empty file: no match, refused
    done = [0]

    def tick(n: int) -> None:
        done[0] += n
        if progress and rel.asset_size:
            progress(min(1.0, done[0] / rel.asset_size))

    return _get(rel.asset_api_url, dest_dir / rel.asset_name, token, rel.asset_size, expected, tick)


def installed_component_id(name: str, install: Path | None = None) -> str:
    install = install or install_dir()
    try:
        return (install / name / "COMPONENT").read_text(encoding="ascii").strip() if install else ""
    except OSError:
        return ""


def plan_parts(manifest: dict, installed: Callable[[str], str]) -> tuple[list[str], list[str]]:
    """(components to download, components to carry over from the current install)."""
    download, carry = [], []
    for name, meta in (manifest.get("components") or {}).items():
        (carry if installed(name) == meta.get("id") else download).append(name)
    return download, carry


def download_parts(rel: Release, dest_dir: Path, token: str = "", progress: Callable[[float], None] | None = None) -> tuple[Path, list[str]] | None:
    """Download only what changed. Returns (staged new build, components to carry
    over), or None when this release has no update parts (use download())."""
    if not rel.manifest_api_url or not rel.assets:
        return None
    with _open(rel.manifest_api_url, token, "application/octet-stream") as r:
        manifest = json.loads(r.read().decode("utf-8"))
    # A release's parts list must name every part with its checksum.
    ok = isinstance(manifest, dict) and isinstance(manifest.get("app"), dict) and isinstance(manifest.get("components", {}), dict)
    parts = [manifest.get("app")] + list((manifest.get("components") or {}).values()) if ok else []
    if not ok or any(not isinstance(m, dict) or not m.get("asset") or not m.get("sha256") for m in parts):
        raise UpdateError("This release's list of parts is incomplete, so PSRelay won't install it. Try again later.")
    want, carry = plan_parts(manifest, installed_component_id)
    items = [("app", manifest["app"])] + [(n, manifest["components"][n]) for n in want]
    total = sum(int(m.get("size") or 0) for _, m in items) or 1
    done = [0]

    def tick(n: int) -> None:
        done[0] += n
        if progress:
            progress(min(1.0, done[0] / total))

    dest_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, meta in items:
        url = (rel.assets.get(meta["asset"]) or (None, 0))[0]
        if not url:
            return None  # incomplete release: fall back to the full zip
        files[name] = _get(url, dest_dir / meta["asset"], token, int(meta.get("size") or 0), str(meta["sha256"]), tick)
    new_build = stage(files["app"], dest_dir / "staging")
    for name in want:
        target = new_build / name
        _safe_extract(files[name], target)
    return new_build, carry


def clear_downloads(folder: Path) -> None:
    """The zips earlier updates left behind (nothing deleted them, so every
    release added its own). Called at start, when no download is running."""
    for p in [*folder.glob("*.zip"), *folder.glob("*.part")]:
        try:
            if p.suffix == ".part" and time.time() - p.stat().st_mtime < 7 * 86400:
                continue  # a download that stopped carries on from here
            p.unlink()
        except OSError:
            pass  # in use: next start


def _safe_extract(zip_path: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    root = target.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            dest = (target / member).resolve()
            if root not in dest.parents and dest != root:
                raise UpdateError("The update archive contains unsafe paths, so it wasn't installed.")
        z.extractall(target)


def stage(zip_path: Path, staging_root: Path) -> Path:
    """Unzip safely and return the folder that contains PSRelay.exe."""
    if staging_root.exists():
        shutil.rmtree(staging_root, ignore_errors=True)
    staging_root.mkdir(parents=True)
    root = staging_root.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            dest = (staging_root / member).resolve()
            if root not in dest.parents and dest != root:
                raise UpdateError("The update archive contains unsafe paths, so it wasn't installed.")
        z.extractall(staging_root)
    for exe in staging_root.rglob("PSRelay.exe"):
        return exe.parent
    raise UpdateError("The update archive doesn't contain PSRelay.exe.")


# ---------------------------------------------------------------------------
# Applying
# ---------------------------------------------------------------------------
def install_dir() -> Path | None:
    """The folder holding PSRelay.exe, or None when running from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def can_write(folder: Path) -> bool:
    probe = folder.parent / f".psrelay-write-test-{os.getpid()}"
    try:
        probe.write_text("x")
        probe.unlink()
        return True
    except OSError:
        return False


def _ps_quote(p: Path | str) -> str:
    return "'" + str(p).replace("'", "''") + "'"


def build_swap_script(pid: int, install: Path, new_build: Path, log: Path, carry: list[str] | None = None) -> str:
    """PowerShell that swaps folders once PSRelay has exited, with rollback.

    carry: component folders (chiaki-ng, engine) that the new build doesn't
    include because they haven't changed: moved over from the old install
    (fast, same disk), and moved back if the update rolls back."""
    old = install.with_name(install.name + ".old")
    names = sorted(set(carry or []) | {"chiaki-ng"})
    carry_ps = "@(" + ", ".join(_ps_quote(n) for n in names) + ")"
    return f"""$ErrorActionPreference = 'Stop'
$install = {_ps_quote(install)}
$new = {_ps_quote(new_build)}
$old = {_ps_quote(old)}
$log = {_ps_quote(log)}
# Never stand inside the folder being renamed: a process's current folder
# can't be renamed on Windows (the v1.2 -> v1.3 "in use" failure).
Set-Location -LiteralPath (Split-Path -Parent $log)
# A log that something else holds (antivirus, a reader) must never stop the
# swap half way: try again for a second, then go on without the line.
function Log($m) {{
  $line = "{{0:u}} {{1}}" -f (Get-Date).ToUniversalTime(), $m
  for ($k = 0; $k -lt 10; $k++) {{ try {{ Add-Content -Path $log -Value $line; return }} catch {{ Start-Sleep -Milliseconds 100 }} }}
}}
try {{
  Log "waiting for PSRelay (pid {pid}) to exit"
  $p = Get-Process -Id {pid} -ErrorAction SilentlyContinue
  if ($p) {{ $p.WaitForExit(30000) | Out-Null }}
  # Then for anything else still running from the install folder (a second
  # PSRelay, a bundled chiaki-ng), up to 15 s.
  $deadline = (Get-Date).AddSeconds(15)
  while ((Get-Date) -lt $deadline) {{
    $busy = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -and $_.Path.StartsWith($install + '\', [StringComparison]::OrdinalIgnoreCase) }})
    if ($busy.Count -eq 0) {{ break }}
    Start-Sleep -Milliseconds 500
  }}
  if (Test-Path $old) {{ Remove-Item -Recurse -Force $old }}
  # WebView2 helper processes can hold the folder for a moment after exit.
  $renamed = $false
  for ($i = 1; $i -le 30 -and -not $renamed; $i++) {{
    try {{ Rename-Item -Path $install -NewName (Split-Path $old -Leaf); $renamed = $true }}
    catch {{ if ($i -eq 30) {{ throw }}; Start-Sleep -Milliseconds 500 }}
  }}
  if ($i -gt 2) {{ Log "install folder was busy; renamed after $($i - 1) tries" }}
  try {{
    # The update is unpacked under %LOCALAPPDATA% (drive C:). Windows
    # PowerShell can't move a folder to another drive, so copy it there.
    if ([IO.Path]::GetPathRoot($new) -ne [IO.Path]::GetPathRoot($install)) {{
      Log "PSRelay is on another drive: copying the new version"
      Copy-Item -Path $new -Destination $install -Recurse
      Remove-Item -Recurse -Force $new -ErrorAction SilentlyContinue
    }} else {{
      Move-Item -Path $new -Destination $install
    }}
    foreach ($c in {carry_ps}) {{
      $from = Join-Path $old $c
      if ((Test-Path $from) -and -not (Test-Path (Join-Path $install $c))) {{
        Move-Item -Path $from -Destination (Join-Path $install $c)
        Log "kept $c from the previous version"
      }}
    }}
    if (-not (Test-Path (Join-Path $install 'PSRelay.exe'))) {{ throw 'PSRelay.exe missing after update' }}
    Log "update installed"
  }} catch {{
    Log "install failed, rolling back: $_"
    foreach ($c in {carry_ps}) {{
      $moved = Join-Path $install $c
      if ((Test-Path $moved) -and -not (Test-Path (Join-Path $old $c))) {{ Move-Item -Path $moved -Destination (Join-Path $old $c) }}
    }}
    # Clear the half-installed folder, retrying while something (antivirus,
    # WebView2) still holds a file; if it won't go, move it aside. Either way
    # the old PSRelay always comes back.
    for ($j = 1; $j -le 10 -and (Test-Path $install); $j++) {{
      try {{ Remove-Item -Recurse -Force $install }} catch {{ Start-Sleep -Milliseconds 500 }}
    }}
    if (Test-Path $install) {{
      $aside = $install + '.failed-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
      Rename-Item -Path $install -NewName (Split-Path $aside -Leaf)
      Log "couldn't remove the failed install; moved it to $aside"
    }}
    Rename-Item -Path $old -NewName (Split-Path $install -Leaf)
    throw
  }}
}} catch {{
  Log "update failed: $_"
}}
Start-Process -FilePath (Join-Path $install 'PSRelay.exe') -WorkingDirectory (Split-Path -Parent $log)
"""


MARKER = "pending-update.json"


def write_marker(updates_dir: Path, to_version: str) -> None:
    """Remember what we're updating to, so the next launch can report the result."""
    (updates_dir / MARKER).write_text(json.dumps({"from": __version__, "to": to_version}), encoding="utf-8")


def read_result(updates_dir: Path, current: str = __version__) -> dict | None:
    """After a restart: {'ok': bool, 'from':, 'to':, 'log':} for the last update, once."""
    marker = updates_dir / MARKER
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _result_from_log(updates_dir, current)
    try:
        marker.unlink()
    except OSError:
        pass
    if not isinstance(data, dict) or "to" not in data:
        return None
    return {"ok": current == data["to"], "from": data.get("from", "?"), "to": data["to"], "log": str(updates_dir / "update.log")}


def _result_from_log(updates_dir: Path, current: str) -> dict | None:
    """Fallback for updates started by v1.0, which wrote update.log but no marker.

    Reports the newest log outcome once, tracked by the log's modification time.
    """
    log = updates_dir / "update.log"
    seen = updates_dir / "update.log.reported"
    try:
        mtime = str(log.stat().st_mtime_ns)
        if seen.exists() and seen.read_text(encoding="utf-8").strip() == mtime:
            return None
        lines = [line for line in log.read_text(encoding="utf-8-sig", errors="replace").splitlines() if line.strip()]
        seen.write_text(mtime, encoding="utf-8")
    except OSError:
        return None
    last = next((line for line in reversed(lines) if "update installed" in line or "update failed" in line), "")
    if not last:
        return None
    return {"ok": "update installed" in last, "from": "?", "to": current, "log": str(log)}


FIRST_RUN_S = 60


def first_run(new_build: Path, cwd: Path) -> None:
    """Start the new build once without a window, before the swap.

    Windows Defender checks new files the first time they load: 22 s and 36 s
    after two updates, with PSRelay open and the controller dead. Now it does so
    while the page still says the update is being checked. Never stops an update."""
    from .applog import log

    t0 = time.monotonic()
    try:
        code = subprocess.run([str(new_build / "PSRelay.exe"), "--self-test"], cwd=str(cwd), timeout=FIRST_RUN_S).returncode
        log.info("New version's first run: %d ms, exit code %s", (time.monotonic() - t0) * 1000, code)
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("New version's first run didn't finish: %s", e)


def apply(new_build: Path, updates_dir: Path, carry: list[str] | None = None) -> None:
    """Start the swap script and return; the caller must quit right after."""
    install = install_dir()
    if install is None:
        raise UpdateError("You're running PSRelay from source. Update it with 'git pull' instead.")
    if sys.platform != "win32":
        raise UpdateError("Self-update is only supported on Windows.")
    if not can_write(install):
        raise UpdateError(f"PSRelay can't write to {install.parent}. Move the PSRelay folder somewhere you own (e.g. Documents) and try again.")
    first_run(new_build, updates_dir)
    script = updates_dir / "apply-update.ps1"
    script.write_text(build_swap_script(os.getpid(), install, new_build, updates_dir / "update.log", carry), encoding="utf-8-sig")
    subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(script)],
        creationflags=0x08000000 | 0x00000200,  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        close_fds=True,
        cwd=str(updates_dir),  # not the install folder, which the helper must rename
    )


def updates_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache")) if sys.platform == "win32" else Path.home() / ".cache"
    return base / "PSRelay" / "updates"
