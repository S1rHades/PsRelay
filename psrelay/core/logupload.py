"""v1.87: every stream's logs go to a private GitHub repository by themselves.

After each stream, PSRelay bundles what that stream wrote (its summary, the
lines PSRelay's own log, the engine's log and chiaki-ng's log gained while it
ran) into one text file, scrubs it with the diagnostics report's redact()
(console keys, PSN tokens, account IDs, emails, long hex/base64 strings), and
puts it in logs/upload-queue/. A background thread sends the queue to
S1rHades/PsRelay-logs through GitHub's contents API, one commit per stream:

    <device id>/<YYYY-MM-DD>/<HHMMSS>-<windows|androidtv>-v<version>.txt(.gz)

Rules:
  - Nothing is sent while a stream runs: the thread waits for it to end, and
    a file is only started between streams. Bundling reads the log files once,
    after the stream ended.
  - It goes through the updater's opener, so the IP fallback for ISPs that
    drop some GitHub servers applies here too (updater.connect_github).
  - A failure keeps the file queued and retries later (1 min, doubling up to
    30 min, and at every start). The queue keeps at most 60 files / 150 MB,
    oldest dropped first.
  - The write token comes from the release build (LOGS_UPLOAD_TOKEN secret,
    written to _logs_key.py by scripts/write_logs_key.py), or from the
    PSRELAY_LOGS_TOKEN environment variable when running from source. Without
    one, files just wait in the queue.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import re
import secrets as _rand
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

from .config import app_dir

REPO = "S1rHades/PsRelay-logs"
API = f"https://api.github.com/repos/{REPO}/contents/"
QUEUE_DIR = "upload-queue"
LOG_GLOBS = ("psrelay*.log", "engine-*.log", "chiaki-*.log")
MAX_FILES = 60
MAX_QUEUE_MB = 150
GZIP_OVER = 256 * 1024     # bigger bundles are stored gzipped
MAX_PART = 24 * 1024 * 1024  # per log, what one stream wrote (head and tail kept beyond this)
RETRY_FIRST_S = 60.0
RETRY_MAX_S = 1800.0
START_DELAY_S = 20.0       # after PSRelay starts, before the first send
OBF = b"PSRelay-logs"


# ---- the token ------------------------------------------------------------------
def unobfuscate(blob: str) -> str:
    raw = base64.b64decode(blob)
    return bytes(b ^ OBF[i % len(OBF)] for i, b in enumerate(raw)).decode()


def obfuscate(token: str) -> str:
    raw = token.encode()
    return base64.b64encode(bytes(b ^ OBF[i % len(OBF)] for i, b in enumerate(raw))).decode()


def token() -> str:
    env = os.environ.get("PSRELAY_LOGS_TOKEN", "").strip()
    if env:
        return env
    try:
        from ._logs_key import KEY  # written by the release build only
    except ImportError:
        return ""
    try:
        return unobfuscate(KEY) if KEY else ""
    except Exception:
        return ""


# ---- anonymising ----------------------------------------------------------------
_MAC = re.compile(r"\b[0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5}\b")
_IPV6 = re.compile(r"(?<![\w:])(?:[0-9a-fA-F]{1,4}:){2,7}(?::|[0-9a-fA-F]{1,4})(?![\w:])|(?<![\w:])(?:[0-9a-fA-F]{1,4}:)*:(?::?[0-9a-fA-F]{1,4})+(?![\w:])|(?<![\w:])::(?![\w:])")
_IPV4 = re.compile(r"(?<![\d.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\d.])")
_USER_DIR = re.compile(r"(?i)([a-z]:[\\/]+(?:users|documents and settings)[\\/]+)[^\\/\s\"']+")
_HOME_DIR = re.compile(r"(/(?:home|Users)/)[^/\s\"']+")
# Kept as they are: they say what went wrong, not who it was (0.0.0.0 = "sent nowhere").
_KEEP_IPS = ("0.0.0.0", "127.0.0.1", "255.255.255.255", "1.1.1.1", "8.8.8.8")


def _ipv4(m: re.Match) -> str:
    ip = m.group(0)
    try:
        a, b, c, d = (int(x) for x in m.groups())
    except ValueError:
        return ip
    if max(a, b, c, d) > 255:
        return ip  # not an address (a version number, a size)
    if ip in _KEEP_IPS:
        return ip
    if a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168):
        return "[lan-ip]"
    if a == 100 and 64 <= b <= 127:
        return "[cgnat-ip]"
    if a == 169 and b == 254:
        return "[link-local-ip]"
    if a >= 224:
        return ip  # multicast/broadcast (discovery)
    return "[public-ip]"


def _ipv6(m: re.Match) -> str:
    t = m.group(0)
    if t.count(":") < 2 or t in ("::", "::1"):
        return t
    if re.fullmatch(r"[0-9:]+", t) and t.count(":") == 2:
        return t  # a time of day (12:34:56)
    return "[ipv6]"


def anonymize(text: str, account: list[str] | None = None, consoles: list[str] | None = None) -> str:
    """The diagnostics report's redact(), then everything that could say who
    or where: console names, this PC's name and user, IP and MAC addresses.
    Whether an address was on the home network, CGNAT or the internet stays."""
    from .diagnostics import redact

    for n in sorted({c for c in consoles or [] if c and len(c) >= 3}, key=len, reverse=True):
        text = text.replace(n, "[console]")
    pc = []
    try:
        import getpass
        import platform as _pf

        pc = [_pf.node(), getpass.getuser()]
    except Exception:
        pass
    text = _USER_DIR.sub(lambda m: m.group(1) + "[user]", text)
    text = _HOME_DIR.sub(lambda m: m.group(1) + "[user]", text)
    for n in sorted({x for x in pc if x and len(x) >= 3}, key=len, reverse=True):
        text = re.sub(r"(?i)(?<![\w])" + re.escape(n) + r"(?![\w])", "[pc]", text)
    text = redact(text, account)
    text = _MAC.sub("[mac]", text)
    text = _IPV6.sub(_ipv6, text)
    text = _IPV4.sub(_ipv4, text)
    return text


def study_summary(summary: dict) -> dict:
    """The stream summary without the console's name."""
    return {k: v for k, v in summary.items() if k not in ("console",)}


# ---- bundling -------------------------------------------------------------------
def logs_dir() -> Path:
    return app_dir() / "logs"


def queue_dir() -> Path:
    return logs_dir() / QUEUE_DIR


def clear_queue(folder: Path | None = None) -> int:
    """v1.92: the player turned stream log sharing off: drop what's waiting."""
    q = folder or queue_dir()
    n = 0
    if q.is_dir():
        for p in q.iterdir():
            if p.is_file():
                try:
                    p.unlink()
                    n += 1
                except OSError:
                    pass
    return n


def device_id() -> str:
    """A random id for this PC (no name, no hardware ids), made once."""
    p = app_dir() / "device-id.txt"
    try:
        v = p.read_text(encoding="ascii").strip()
        if len(v) == 8 and all(c in "0123456789abcdef" for c in v):
            return v
    except OSError:
        pass
    v = _rand.token_hex(4)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(v, encoding="ascii")
    except OSError:
        pass
    return v


def mark(folder: Path | None = None) -> dict:
    """Where each log ends now (call when a stream starts)."""
    folder = folder or logs_dir()
    out = {"t": time.time(), "sizes": {}}
    for pattern in LOG_GLOBS:
        for p in folder.glob(pattern):
            try:
                out["sizes"][p.name] = p.stat().st_size
            except OSError:
                pass
    return out


def _since(p: Path, offset: int) -> str:
    size = p.stat().st_size
    if size < offset:  # replaced since (a new file under the same name)
        offset = 0
    with open(p, "rb") as f:
        if size - offset <= MAX_PART:
            f.seek(offset)
            data = f.read()
        else:
            f.seek(offset)
            head = f.read(MAX_PART // 4)
            f.seek(size - (MAX_PART * 3) // 4)
            data = head + f"\n[... {size - offset - MAX_PART} bytes skipped ...]\n".encode() + f.read()
    return data.decode("utf-8", errors="replace")


def collect(m: dict, folder: Path | None = None) -> list[tuple[str, str]]:
    """(file name, what it gained since mark m), for each log written to since."""
    folder = folder or logs_dir()
    out = []
    files = sorted({p for pattern in LOG_GLOBS for p in folder.glob(pattern)}, key=lambda p: p.name)
    for p in files:
        try:
            if p.stat().st_mtime < m["t"] - 2 and p.name not in m["sizes"]:
                continue
            text = _since(p, m["sizes"].get(p.name, 0))
        except OSError:
            continue
        if text.strip():
            out.append((p.name, text))
    return out


def bundle(summary: dict, m: dict, extra_secrets: list[str] | None = None, platform: str = "windows",
           version: str | None = None, folder: Path | None = None, consoles: list[str] | None = None) -> str:
    from .. import __version__

    lines = [
        f"PSRelay stream logs: v{version or __version__} on {platform}, device {device_id()}",
        f"Stream started {time.strftime('%Y-%m-%d %H:%M:%S %z', time.localtime(m['t']))}, "
        f"bundled {time.strftime('%Y-%m-%d %H:%M:%S %z')}",
        "",
        "== Summary ==",
        json.dumps(study_summary(summary), indent=1, ensure_ascii=True, default=str),
    ]
    for name, text in collect(m, folder):
        lines += ["", f"== {name} (this stream's lines) ==", text.rstrip("\n")]
    return anonymize("\n".join(lines), extra_secrets, consoles) + "\n"


def _name(m: dict, platform: str, version: str) -> str:
    stamp = time.strftime("%Y-%m-%d/%H%M%S", time.localtime(m["t"]))
    return f"{device_id()}/{stamp}-{platform}-v{version}"


def enqueue(text: str, m: dict, platform: str = "windows", version: str | None = None) -> Path:
    """Put one stream's bundle in the queue. The file name carries its path in the repository."""
    from .. import __version__

    q = queue_dir()
    q.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    ext = ".txt"
    if len(data) > GZIP_OVER:
        data, ext = gzip.compress(data, 6), ".txt.gz"
    rel = _name(m, platform, version or __version__) + ext
    path = q / rel.replace("/", "__")
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    trim(q)
    return path


def trim(q: Path, max_files: int = MAX_FILES, max_mb: float = MAX_QUEUE_MB) -> list[Path]:
    files = sorted((p for p in q.iterdir() if p.is_file() and not p.name.endswith(".part")), key=lambda p: p.name)
    gone = []
    total = sum(p.stat().st_size for p in files)
    while files and (len(files) > max_files or total > max_mb * 1024 * 1024):
        p = files.pop(0)
        total -= p.stat().st_size
        try:
            p.unlink()
            gone.append(p)
        except OSError:
            pass
    return gone


def queue_stream(summary: dict, m: dict | None, extra_secrets: list[str] | None = None,
                 consoles: list[str] | None = None) -> Path | None:
    """After a stream: bundle and queue its logs. Never raises."""
    from .applog import log

    if not m:
        return None
    try:
        p = enqueue(bundle(summary, m, extra_secrets, consoles=consoles), m)
        log.info("Stream logs queued for upload: %s", p.name)
        return p
    except Exception:
        log.exception("Couldn't queue the stream's logs for upload")
        return None


# ---- sending --------------------------------------------------------------------
class UploadError(Exception):
    def __init__(self, msg: str, retry: bool = True):
        super().__init__(msg)
        self.retry = retry


def put(rel: str, data: bytes, tok: str, opener=None, timeout: float = 60) -> None:
    """Create rel in the logs repository. An existing file (an earlier try
    that got through without its answer arriving) counts as sent."""
    from .. import __version__
    from . import updater

    body = json.dumps({"message": f"logs: {rel}", "content": base64.b64encode(data).decode()}).encode()
    req = urllib.request.Request(API + urllib.parse.quote(rel), data=body, method="PUT", headers={
        "User-Agent": f"PSRelay-Logs/{__version__}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Authorization": f"Bearer {tok}",
        "Content-Type": "application/json",
    })
    try:
        with (opener or updater._opener).open(req, timeout=timeout) as r:
            r.read()
    except urllib.error.HTTPError as e:
        if e.code == 422:  # "sha wasn't supplied": it's already there
            return
        if e.code in (401, 403, 404):
            why = {401: "renewed or expired: this build needs the new one",
                   404: "it can't see the logs repository: check its repository access",
                   403: "it lacks Contents write access"}[e.code]
            raise UploadError(f"GitHub refused the logs token ({e.code}: {why})", retry=False) from e
        raise UploadError(f"GitHub answered {e.code} {e.reason}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise UploadError(f"couldn't reach GitHub: {getattr(e, 'reason', None) or e}") from e


def rel_path(p: Path) -> str:
    return p.name.replace("__", "/")


class Uploader:
    """Sends the queue between streams. busy() says whether a stream runs."""

    def __init__(self, busy: Callable[[], bool], tok: Callable[[], str] = token, send=put,
                 folder: Callable[[], Path] = queue_dir, sleep_s: float = 5.0):
        self.busy, self.tok, self.send, self.folder = busy, tok, send, folder
        self.sleep_s = sleep_s
        self._kick = threading.Event()
        self._stop = threading.Event()
        self.retry_s = RETRY_FIRST_S
        self._thread: threading.Thread | None = None
        self.sent = 0

    def start(self, delay: float = START_DELAY_S):
        if self._thread:
            return
        self._thread = threading.Thread(target=self._run, args=(delay,), name="psrelay-logs", daemon=True)
        self._thread.start()

    def kick(self):
        self.retry_s = RETRY_FIRST_S
        self._kick.set()

    def stop(self):
        self._stop.set()
        self._kick.set()

    def pending(self) -> list[Path]:
        q = self.folder()
        if not q.is_dir():
            return []
        return sorted((p for p in q.iterdir() if p.is_file() and not p.name.endswith(".part")), key=lambda p: p.name)

    def run_once(self) -> str:
        """Send what's queued, oldest first. 'idle' | 'busy' | 'no-token' | 'failed' | 'refused'."""
        from .applog import log

        files = self.pending()
        if not files:
            return "idle"
        tok = self.tok()
        if not tok:
            return "no-token"
        for p in files:
            if self.busy() or self._stop.is_set():
                return "busy"
            try:
                self.send(rel_path(p), p.read_bytes(), tok)
            except UploadError as e:
                log.warning("Stream logs upload: %s (%d waiting)", e, len(files))
                return "failed" if e.retry else "refused"
            except OSError:
                continue
            try:
                p.unlink()
            except OSError:
                pass
            self.sent += 1
            log.info("Stream logs uploaded: %s", rel_path(p))
        return "idle"

    def _run(self, delay: float):
        self._kick.wait(delay)
        while not self._stop.is_set():
            self._kick.clear()
            while self.busy() and not self._stop.is_set():
                self._stop.wait(self.sleep_s)
            try:
                state = self.run_once()
            except Exception:
                state = "failed"
            if state == "idle":
                self.retry_s = RETRY_FIRST_S
                self._kick.wait()
            elif state == "busy":
                continue
            else:
                wait = self.retry_s if state == "failed" else RETRY_MAX_S
                self.retry_s = min(self.retry_s * 2, RETRY_MAX_S)
                self._kick.wait(wait)
