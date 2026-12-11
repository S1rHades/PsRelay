"""Network helpers: console discovery, latency/loss sampling and MTU tuning.

Discovery uses the PlayStation discovery protocol (UDP 9302 for PS5): send
"SRCH * HTTP/1.1", consoles answer "HTTP/1.1 200 Ok" when awake or
"HTTP/1.1 620 Server Standby" when in rest mode, plus host-name/host-type lines.
"""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass

PS5_DISCOVERY_PORT = 9302
SRCH = b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030010\n"


@dataclass
class Discovered:
    host: str
    name: str
    awake: bool
    host_type: str
    # v2.3: the game running on the console, when it says (awake only)
    app_id: str = ""
    app_name: str = ""

    def as_dict(self):
        return {"host": self.host, "name": self.name, "awake": self.awake, "type": self.host_type,
                "app_id": self.app_id, "app_name": self.app_name}


def parse_discovery_reply(data: bytes, addr: str) -> Discovered | None:
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or not lines[0].startswith("HTTP/1.1"):
        return None
    parts = lines[0].split(" ", 2)
    if len(parts) < 2:
        return None
    code = parts[1]
    fields = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip().lower()] = v.strip()
    return Discovered(
        host=addr,
        name=fields.get("host-name", addr),
        awake=code == "200",
        host_type=fields.get("host-type", "PS5"),
        app_id=fields.get("running-app-titleid", "") if code == "200" else "",
        app_name=fields.get("running-app-name", "") if code == "200" else "",
    )


def wakeup_packet(credential: int) -> bytes:
    """chiaki-ng's WAKEUP packet (lib/src/discovery.c), NUL-terminated like its sendto."""
    return (
        "WAKEUP * HTTP/1.1\n"
        "client-type:vr\n"
        "auth-type:R\n"
        "model:w\n"
        "app-type:r\n"
        f"user-credential:{int(credential)}\n"
        "device-discovery-protocol-version:00030010\n"
    ).encode("ascii") + b"\x00"


def send_wakeup(host: str, credential: int) -> None:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(wakeup_packet(credential), (host, PS5_DISCOVERY_PORT))
    finally:
        s.close()


def console_awake(host: str, timeout: float = 0.5) -> bool | None:
    """True = on, False = rest mode, None = no answer. Returns on the first reply."""
    d = console_info(host, timeout)
    return d.awake if d else None


def console_info(host: str, timeout: float = 0.5) -> Discovered | None:
    """The console's discovery reply (awake, and the running game), or None."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(timeout)
        s.sendto(SRCH, (host, PS5_DISCOVERY_PORT))
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                data, (addr, _) = s.recvfrom(2048)
            except (socket.timeout, OSError):
                return None
            d = parse_discovery_reply(data, addr)
            if d and addr == host:
                return d
        return None
    except OSError:
        return None
    finally:
        s.close()


MAX_SWEEP_HOSTS = 1024  # a /22 at most: home networks are almost always a /24


def local_networks() -> list[tuple[str, int]]:
    """(this PC's IPv4 address, prefix length) for each private network adapter that's up."""
    import ipaddress

    try:
        import psutil
    except ImportError:
        return []
    up = {n for n, st in psutil.net_if_stats().items() if st.isup}
    out = []
    for name, addrs in psutil.net_if_addrs().items():
        if name not in up:
            continue
        for a in addrs:
            if a.family != socket.AF_INET or not a.netmask:
                continue
            try:
                net = ipaddress.ip_network(f"{a.address}/{a.netmask}", strict=False)
            except ValueError:
                continue
            if net.is_private and not ipaddress.ip_address(a.address).is_loopback and not ipaddress.ip_address(a.address).is_link_local:
                out.append((a.address, net.prefixlen))
    return out


def discovery_targets(networks: list[tuple[str, int]], sweep: bool) -> list[str]:
    """Directed broadcasts for every local network, plus (sweep) every host address.

    Why: Windows sends 255.255.255.255 out of one adapter only (wrong with VPN or
    virtual adapters), and Windows Firewall often drops the console's reply to a
    broadcast. A reply to a message sent straight to the console's own address
    is always let through, so sweeping finds consoles the broadcast can't."""
    import ipaddress

    out: list[str] = []
    budget = MAX_SWEEP_HOSTS
    for ip, prefix in networks:
        net = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
        out.append(str(net.broadcast_address))
        if sweep and net.num_addresses - 2 <= budget:
            hosts = [str(h) for h in net.hosts() if str(h) != ip]
            budget -= len(hosts)
            out.extend(hosts)
    return list(dict.fromkeys(out))


def discover(targets: list[str] | None = None, timeout: float = 1.2, sweep: bool = True) -> list[Discovered]:
    """Broadcast, directed broadcasts, unicast to known hosts and (sweep) to every
    address on the local networks. Returns each console once."""
    found: dict[str, Discovered] = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        if sys.platform == "win32" and hasattr(socket, "SIO_UDP_CONNRESET"):
            # Otherwise an "unreachable" reply from any swept address makes
            # recvfrom fail and discovery stop early.
            sock.ioctl(socket.SIO_UDP_CONNRESET, False)
        sock.settimeout(0.2)
        sock.bind(("", 0))
        dests = ["255.255.255.255"] + [t for t in (targets or []) if t]
        try:
            dests += discovery_targets(local_networks(), sweep)
        except Exception:
            pass
        for d in dict.fromkeys(dests):
            try:
                sock.sendto(SRCH, (d, PS5_DISCOVERY_PORT))
            except OSError:
                pass
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                data, (addr, _) = sock.recvfrom(2048)
            except socket.timeout:
                continue
            except ConnectionResetError:
                continue
            except OSError:
                break
            d = parse_discovery_reply(data, addr)
            if d:
                found[d.host] = d
    finally:
        sock.close()
    return list(found.values())


# ---------------------------------------------------------------------------
# Latency / loss
# ---------------------------------------------------------------------------
class LatencyMonitor:
    """ICMP echo to the console every second, on a background thread.

    Uses Windows' IcmpSendEcho (no subprocess, no admin). Loss is the share of
    the last 30 echoes that got no reply, a decent proxy for Wi-Fi packet loss.
    """

    def __init__(self, host: str, interval: float = 1.0):
        self.host = host
        self.interval = interval
        self.samples: deque[float | None] = deque(maxlen=30)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self._run, name="psrelay-ping", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self):
        pinger = _make_pinger(self.host)
        while not self._stop.is_set():
            self.samples.append(pinger())
            self._stop.wait(self.interval)

    def snapshot(self) -> dict:
        got = [s for s in self.samples if s is not None]
        n = len(self.samples)
        return {
            "ping_ms": round(sorted(got)[len(got) // 2], 1) if got else None,  # median
            "jitter_ms": round(max(got) - min(got), 1) if len(got) > 1 else None,
            "loss_pct": round(100 * (n - len(got)) / n, 1) if n else None,
        }


def _make_pinger(host: str):
    if sys.platform == "win32":
        try:
            return _win_icmp_pinger(host)
        except Exception:
            pass
    return lambda: _tcp_ping(host)


def _win_icmp_pinger(host: str):
    import ctypes
    from ctypes import wintypes

    iphlpapi = ctypes.windll.iphlpapi
    addr = int.from_bytes(socket.inet_aton(socket.gethostbyname(host)), "little")

    class ICMP_ECHO_REPLY(ctypes.Structure):
        _fields_ = [
            ("Address", wintypes.ULONG),
            ("Status", wintypes.ULONG),
            ("RoundTripTime", wintypes.ULONG),
            ("DataSize", wintypes.USHORT),
            ("Reserved", wintypes.USHORT),
            ("Data", ctypes.c_void_p),
            ("Options", ctypes.c_ubyte * 8),
        ]

    iphlpapi.IcmpCreateFile.restype = wintypes.HANDLE
    handle = iphlpapi.IcmpCreateFile()
    payload = b"psrelay"
    buf = ctypes.create_string_buffer(ctypes.sizeof(ICMP_ECHO_REPLY) + len(payload) + 8)

    def ping():
        t0 = time.perf_counter()
        n = iphlpapi.IcmpSendEcho(handle, addr, payload, len(payload), None, buf, len(buf), 800)
        if n == 0:
            return None
        reply = ICMP_ECHO_REPLY.from_buffer_copy(buf)
        if reply.Status != 0:
            return None
        # RoundTripTime has 1 ms resolution; use the wall clock for sub-ms LAN pings.
        return min(float(reply.RoundTripTime) + 0.99, (time.perf_counter() - t0) * 1000)

    return ping


def _tcp_ping(host: str, port: int = 9295, timeout: float = 0.8) -> float | None:
    """Fallback: time a TCP connect (accepted or refused both prove the host is up)."""
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except ConnectionRefusedError:
        pass
    except OSError:
        return None
    return (time.perf_counter() - t0) * 1000


# ---------------------------------------------------------------------------
# MTU
# ---------------------------------------------------------------------------
def interface_for(host: str) -> str | None:
    """Name of the local adapter that routes to `host`."""
    try:
        import psutil
    except ImportError:
        return None
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((host, 9))  # no packet is sent for UDP connect
        local_ip = s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()
    for name, addrs in psutil.net_if_addrs().items():
        if any(a.address == local_ip for a in addrs):
            return name
    return None


def apply_mtu(host: str, mtu: int) -> tuple[bool, str]:
    """Set the adapter's IPv4 MTU until next reboot (`store=active`).

    Needs administrator rights, so Windows shows a UAC prompt. Nothing is
    changed permanently: a reboot or 'Reset MTU' restores the default.
    """
    if sys.platform != "win32":
        return False, "MTU tuning is only available on Windows."
    iface = interface_for(host)
    if not iface:
        return False, "Couldn't tell which network adapter reaches the console; MTU left unchanged."
    args = f'interface ipv4 set subinterface "{iface}" mtu={int(mtu)} store=active'
    try:
        import ctypes

        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "netsh", args, None, 0)
    except Exception as e:
        return False, f"Couldn't change the MTU: {e}"
    if rc <= 32:
        return False, "MTU change was cancelled, so the system default is in use."
    return True, f"MTU set to {mtu} on {iface} until you restart Windows."


def current_mtu(host: str) -> int | None:
    if sys.platform != "win32":
        return None
    iface = interface_for(host)
    if not iface:
        return None
    try:
        out = subprocess.run(
            ["netsh", "interface", "ipv4", "show", "subinterfaces"],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=0x08000000,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in out.splitlines():
        if line.rstrip().endswith(iface):
            try:
                return int(line.split()[0])
            except (ValueError, IndexError):
                return None
    return None
