"""One text report for sharing when something goes wrong.

Settings → PSRelay → Diagnostics report saves it to the Desktop (and can copy
it), so it can be attached or pasted into a chat. It has everything needed to
diagnose a problem: versions, PC and network details, settings, the last
streams' summaries and the tail of each log. Secrets are removed: console
keys, PSN tokens and account IDs never appear, and long hex/base64 strings
are blanked as a safety net.
"""

from __future__ import annotations

import json
import platform
import re
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from .config import app_dir

MAX_TAIL_LINES = 250

_SECRET_KEYS = re.compile(r"(?i)\b(regist_key|morning|rp_key|psn_token|access_token|refresh_token|auth_token|psn_account_id|token|password|secret)\b(\s*[=:]\s*)(\S+)")
_HEX = re.compile(r"\b[0-9a-fA-F]{32,}\b")
_B64 = re.compile(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/_-]{40,}={0,2}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def redact(text: str, extra: list[str] | None = None) -> str:
    for s in extra or []:
        if s and len(s) >= 4:
            text = text.replace(s, "[account]")
    text = _SECRET_KEYS.sub(lambda m: f"{m.group(1)}{m.group(2)}[removed]", text)
    text = _HEX.sub("[hex]", text)
    text = _B64.sub("[removed]", text)
    text = _EMAIL.sub("[email]", text)
    return text


def tail(path: Path, n: int = MAX_TAIL_LINES) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(none)"
    return "\n".join(lines[-n:]) or "(empty)"


def _latest(pattern: str) -> Path | None:
    files = sorted((app_dir() / "logs").glob(pattern), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def _engine_version() -> str:
    from . import engine

    exe = engine.find_engine()
    if not exe:
        return "not in this copy"
    try:
        p = subprocess.run([str(exe), "--version"], capture_output=True, text=True, errors="replace", timeout=15)
        return p.stdout.strip() or f"exit {p.returncode}"
    except Exception as e:
        return f"didn't start: {e}"


SONY_HOSTS = (
    "auth.api.sonyentertainmentnetwork.com",  # PSN sign-in
    "ca.account.sony.com",                    # PSN sign-in page
    "web.np.playstation.com",                 # console list
    "m.np.playstation.com",                   # PSN connection sessions
)
CONTROL_HOSTS = ("www.google.com",)


def _probe(host: str, family, timeout: float = 6.0) -> str:
    """'ok 42 ms (tls 120 ms)' or why it failed, for one address family."""
    import socket
    import ssl

    t0 = time.perf_counter()
    try:
        infos = socket.getaddrinfo(host, 443, family, socket.SOCK_STREAM)
    except OSError as e:
        return f"no address ({e.strerror or e})"
    addr = infos[0][4]
    try:
        with socket.create_connection(addr[:2], timeout=timeout) as sock:
            tcp = (time.perf_counter() - t0) * 1000
            t1 = time.perf_counter()
            ctx = ssl.create_default_context()
            with ctx.wrap_socket(sock, server_hostname=host) as tls:
                tls.settimeout(timeout)
                tls.sendall(f"HEAD / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
                tls.recv(64)
            return f"ok, connect {tcp:.0f} ms, secure+reply {(time.perf_counter() - t1) * 1000:.0f} ms ({addr[0]})"
    except Exception as e:
        return f"FAILED after {(time.perf_counter() - t0) * 1000:.0f} ms: {type(e).__name__} {e} ({addr[0]})"


def connection_test(extra_hosts: list[str] | None = None) -> list[str]:
    """How this PC reaches Sony's PSN servers, over IPv4 and IPv6, three times each."""
    import socket

    out = []
    for host in (*SONY_HOSTS, *(extra_hosts or []), *CONTROL_HOSTS):
        for fam, name in ((socket.AF_INET, "IPv4"), (socket.AF_INET6, "IPv6")):
            results = [_probe(host, fam) for _ in range(3 if fam == socket.AF_INET else 1)]
            out.append(f"{host} {name}: " + " | ".join(results))
    return out


def _push_host() -> list[str]:
    """The PSN connection server the engine last used (from its log)."""
    p = _latest("engine-*.log")
    if not p:
        return []
    hosts = re.findall(r"connecting to ([\w.-]+pushcl[\w.-]+)", tail(p, 400))
    return hosts[-1:]


def build(cfg, psn_account=None, chiaki_exe=None) -> str:
    from .. import __version__
    from . import hwcheck, report

    out: list[str] = []
    add = out.append
    add("PSRelay diagnostics report")
    add(f"Created: {time.strftime('%Y-%m-%d %H:%M:%S %z')}")
    add(f"PSRelay: v{__version__} ({'installed build' if getattr(sys, 'frozen', False) else 'from source'})")
    add(f"Windows: {platform.platform()}  Python {platform.python_version()}")
    try:
        import psutil

        add(f"CPU: {platform.processor() or '?'}  cores {psutil.cpu_count()}  RAM {round(psutil.virtual_memory().total / 2**30, 1)} GB")
    except Exception:
        pass
    try:
        add("GPU: " + "; ".join(f"{g.name} (HEVC {'yes' if g.hevc else 'no' if g.hevc is False else '?'})" for g in hwcheck.detect_gpus()))
    except Exception as e:
        add(f"GPU: couldn't read ({e})")
    add(f"Streaming engine: {_engine_version()}")
    add(f"chiaki-ng: {chiaki_exe or 'not found'}")
    host = cfg.consoles[cfg.last_console].host if cfg.consoles else ""
    if host:
        try:
            link = hwcheck.detect_link(host)
            add(f"Network to console: {asdict(link)}")
        except Exception:
            pass
    add("")
    add("== Connection to Sony's PSN servers (3 tries over IPv4, 1 over IPv6) ==")
    try:
        out.extend(connection_test(_push_host()))
    except Exception as e:
        add(f"couldn't run: {e}")
    add("")
    add("== Settings ==")
    c = asdict(cfg)
    c["consoles"] = [{"name": x["name"], "host": x["host"] or "(PSN)", "added": "PSN" if x.get("duid") else "paired"} for x in c.get("consoles", [])]
    add(json.dumps(c, indent=1, default=str))
    add(f"PSN: {'signed in' if psn_account else 'not signed in'}"
        + (f", PSN connections {'ready' if psn_account.remote_ready else 'need a new sign-in'}" if psn_account else ""))
    add("")
    add("== Recent streams (newest last) ==")
    for s in report.recent(8):
        add(json.dumps({k: v for k, v in s.items() if k != "game"}, ensure_ascii=True))  # summaries from before v2.34 can name a game
    for title, pattern in (("PSRelay log", "psrelay*.log"), ("Engine log", "engine-*.log"), ("chiaki-ng log", "chiaki-*.log")):
        p = _latest(pattern)
        add("")
        add(f"== {title}: {p.name if p else 'none'} ==")
        if p:
            add(tail(p))
    secrets = []
    if psn_account:
        secrets += [psn_account.account_id, psn_account.online_id, psn_account.user_id, psn_account.duid]
    return redact("\n".join(out), secrets) + "\n"


def save_to_desktop(text: str) -> Path:
    desktop = Path.home() / "Desktop"
    if not desktop.is_dir():
        desktop = app_dir()
    path = desktop / f"PSRelay-report-{time.strftime('%Y%m%d-%H%M')}.txt"
    path.write_text(text, encoding="utf-8")
    return path
