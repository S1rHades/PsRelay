"""'Check hardware & Wi-Fi': look at this PC and its link to the console, then
recommend stream settings the user can apply or ignore.

What is measured (all read-only, about 3 seconds):
  * GPU name(s) and whether they can hardware-decode HEVC (by GPU generation;
    Windows has no cheap API that answers "can D3D11VA decode HEVC Main?")
  * CPU core count and speed
  * the adapter that reaches the console: Ethernet or Wi-Fi, link speed, and
    for Wi-Fi the band, signal and receive rate (`netsh wlan show interfaces`)
  * ping, jitter and loss to the console (10 echoes)

`recommend()` is a pure function, so the rules are unit-tested.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field

from .config import StreamSettings

CREATE_NO_WINDOW = 0x08000000


@dataclass
class GPU:
    name: str
    hevc: bool | None  # None = unknown model


@dataclass
class Link:
    kind: str = "unknown"  # "ethernet" | "wifi" | "vpn" | "unknown"
    name: str = ""
    speed_mbps: int | None = None  # negotiated link speed
    band: str | None = None  # "2.4 GHz" | "5 GHz" | "6 GHz"
    signal_pct: int | None = None
    rx_mbps: int | None = None  # Wi-Fi receive rate


@dataclass
class Latency:
    ping_ms: float | None = None
    jitter_ms: float | None = None
    loss_pct: float | None = None


@dataclass
class Report:
    gpus: list[GPU] = field(default_factory=list)
    cpu_cores: int | None = None
    cpu_ghz: float | None = None
    link: Link = field(default_factory=Link)
    latency: Latency = field(default_factory=Latency)
    console: str = ""

    def as_dict(self):
        return asdict(self)


# ---------------------------------------------------------------------------
# GPU
# ---------------------------------------------------------------------------
_HEVC_YES = [
    r"\brtx\b", r"gtx\s*(10|16)\d\d", r"gtx\s*9[56]0\b", r"quadro\s*(p|rtx|t)\d", r"\b(a|l)\d{3,4}\b",  # NVIDIA
    r"radeon\s*(rx|pro)?\s*(4|5|6|7|9)\d\d\b", r"\brx\s*(4|5)\d\d\b", r"\brx\s*(5|6|7|9)\d{3}\b", r"vega", r"radeon\s*\d{3}m\b", r"radeon\(tm\)\s*graphics", r"radeon graphics",  # AMD
    r"uhd graphics", r"iris\s*(xe|plus|pro)?", r"\barc\b", r"hd graphics\s*(5|6)\d\d\b",  # Intel 6th gen+
]
_HEVC_NO = [r"gtx\s*(4|5|6|7)\d\d\b", r"gtx\s*9[78]0", r"hd graphics\s*(2|3|4)\d{3}\b", r"hd graphics\s*$", r"basic (display|render)"]


def gpu_hevc_support(name: str) -> bool | None:
    n = name.lower()
    if any(re.search(p, n) for p in _HEVC_NO):
        return False
    if any(re.search(p, n) for p in _HEVC_YES):
        return True
    return None


def detect_gpus() -> list[GPU]:
    if sys.platform != "win32":
        return []
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"],
            capture_output=True, text=True, errors="replace", timeout=8, creationflags=CREATE_NO_WINDOW,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [GPU(name=line.strip(), hevc=gpu_hevc_support(line)) for line in out.splitlines() if line.strip()]


# ---------------------------------------------------------------------------
# Network
# ---------------------------------------------------------------------------
_VPN_HINT = re.compile(r"vpn|tap|tun|wireguard|tailscale|zerotier|nordlynx|hamachi", re.I)
_WIFI_HINT = re.compile(r"wi-?fi|wlan|wireless|802\.11", re.I)


def parse_netsh_wlan(text: str) -> dict:
    """Fields from `netsh wlan show interfaces` (English Windows; others → partial)."""
    f = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        f[k.strip().lower()] = v.strip()
    out: dict = {"name": f.get("name")}
    band = f.get("band")
    if not band and f.get("channel", "").isdigit():
        ch = int(f["channel"])
        band = "2.4 GHz" if ch <= 14 else "5 GHz"
    out["band"] = band
    m = re.match(r"(\d+)", f.get("signal", ""))
    out["signal_pct"] = int(m.group(1)) if m else None
    m = re.match(r"([\d.]+)", f.get("receive rate (mbps)", ""))
    out["rx_mbps"] = int(float(m.group(1))) if m else None
    return out


def parse_adapter(text: str) -> bool:
    """True for a VPN's adapter, from "<HardwareInterface>|<description>" (a VPN
    names its adapter as it likes: on 20 Dec one was logged as "ethernet").
    Hyper-V's virtual switch and a phone's internet over Bluetooth have no
    network card of their own either, but aren't one."""
    hardware, _, desc = text.strip().partition("|")
    return bool(_VPN_HINT.search(desc)) or (hardware.lower() == "false" and not re.search("hyper-v|bluetooth", desc, re.I))


def adapter_info(iface: str) -> str:
    """Get-NetAdapter doesn't list VPNs made in Windows Settings: a name it
    doesn't know is "False|". Empty when the command itself fails."""
    try:
        return subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "$a = Get-NetAdapter -ErrorAction Stop | Where-Object Name -eq $env:PSRELAY_IFACE | Select-Object -First 1; '{0}|{1}' -f [bool]$a.HardwareInterface, $a.InterfaceDescription"],
            capture_output=True, text=True, errors="replace", timeout=15, creationflags=CREATE_NO_WINDOW,
            env={**os.environ, "PSRELAY_IFACE": iface},
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def detect_link(host: str) -> Link:
    from .network import interface_for

    link = Link()
    iface = interface_for(host) if host else None
    if not iface:
        return link
    link.name = iface
    try:
        import psutil

        st = psutil.net_if_stats().get(iface)
        if st and st.speed:
            link.speed_mbps = st.speed
    except Exception:
        pass
    if _VPN_HINT.search(iface):
        link.kind = "vpn"
        return link
    wlan = {}
    if sys.platform == "win32":
        try:
            text = subprocess.run(
                ["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, errors="replace", timeout=5,
                creationflags=CREATE_NO_WINDOW,
            ).stdout
            wlan = parse_netsh_wlan(text)
        except (OSError, subprocess.TimeoutExpired):
            pass
    if _WIFI_HINT.search(iface) or (wlan.get("name") and wlan["name"] == iface):
        link.kind = "wifi"
        link.band, link.signal_pct, link.rx_mbps = wlan.get("band"), wlan.get("signal_pct"), wlan.get("rx_mbps")
    else:
        link.kind = "vpn" if sys.platform == "win32" and parse_adapter(adapter_info(iface)) else "ethernet"
    return link


def measure_latency(host: str, count: int = 10) -> Latency:
    from .network import _make_pinger

    if not host:
        return Latency()
    ping = _make_pinger(host)
    samples = []
    for _ in range(count):
        samples.append(ping())
        time.sleep(0.15)
    got = sorted(s for s in samples if s is not None)
    if not got:
        return Latency(None, None, 100.0)
    return Latency(
        ping_ms=round(got[len(got) // 2], 1),
        jitter_ms=round(got[-1] - got[0], 1) if len(got) > 1 else 0.0,
        loss_pct=round(100 * (count - len(got)) / count, 1),
    )


def run_check(host: str) -> Report:
    r = Report(console=host or "")
    r.gpus = detect_gpus()
    r.cpu_cores = os.cpu_count()
    try:
        import psutil

        f = psutil.cpu_freq()
        r.cpu_ghz = round(f.max / 1000, 1) if f and f.max else None
    except Exception:
        pass
    r.link = detect_link(host)
    r.latency = measure_latency(host)
    return r


# ---------------------------------------------------------------------------
# Recommendation
# ---------------------------------------------------------------------------
@dataclass
class Recommendation:
    settings: StreamSettings
    reasons: dict  # field -> plain-English reason
    warnings: list[str]


def recommend(r: Report) -> Recommendation:
    reasons, warnings = {}, []
    hevc = [g.hevc for g in r.gpus]
    if any(h is True for h in hevc):
        codec, reasons["codec"] = "h265", "Your GPU decodes HEVC in hardware: sharper picture at the same bitrate."
    elif r.gpus and all(h is False for h in hevc):
        codec, reasons["codec"] = "h264", "Your GPU can't decode HEVC in hardware, so H.264 avoids slow software decoding."
    elif r.gpus:
        codec, reasons["codec"] = "h264", "PSRelay doesn't recognise your GPU, so H.264 is the safe choice. Try HEVC if it looks fine."
    else:
        codec, reasons["codec"] = "h265", "Couldn't read your GPU; most PCs from 2016 on decode HEVC."

    res, fps = 1080, 60
    weak_cpu = r.cpu_cores is not None and r.cpu_cores <= 2
    L, lat = r.link, r.latency

    if L.kind == "ethernet":
        if L.speed_mbps and L.speed_mbps >= 1000:
            bitrate, reasons["bitrate"] = 40, "Gigabit Ethernet has plenty of headroom."
        elif L.speed_mbps and L.speed_mbps >= 100:
            bitrate, reasons["bitrate"] = 25, "100 Mbps Ethernet: 25 Mbps leaves room for everything else."
        else:
            bitrate, reasons["bitrate"] = 30, "Wired connection."
    elif L.kind == "wifi":
        if L.band and L.band.startswith("2.4"):
            bitrate, res = 15, 720
            reasons["bitrate"] = "2.4 GHz Wi-Fi is crowded and slow; a low bitrate avoids drop-outs."
            reasons["resolution"] = "720p is much steadier on 2.4 GHz Wi-Fi."
            warnings.append("Switch this PC to your router's 5 GHz network if you can. It's the biggest single improvement.")
        elif (L.rx_mbps or 0) >= 400 and (L.signal_pct or 0) >= 70:
            bitrate, reasons["bitrate"] = 30, f"Strong {L.band or '5 GHz'} Wi-Fi ({L.rx_mbps} Mbps link, {L.signal_pct}% signal)."
        else:
            bitrate = 20
            reasons["bitrate"] = "Wi-Fi with a modest link" + (f" ({L.rx_mbps} Mbps, {L.signal_pct}% signal)" if L.rx_mbps else "") + ": 20 Mbps keeps it steady."
    elif L.kind == "vpn":
        bitrate, reasons["bitrate"] = 15, "Traffic goes through a VPN, which adds overhead."
        warnings.append("Streaming through a VPN adds latency. Turn it off for home streaming if you can.")
    else:
        bitrate, reasons["bitrate"] = 25, "Couldn't identify the connection, so this is a middle setting."

    if lat.loss_pct is not None and lat.loss_pct >= 100:
        warnings.append("The console didn't answer pings. Make sure it's on and on the same network (or that ping is allowed).")
    else:
        if lat.loss_pct and lat.loss_pct > 1:
            bitrate = max(15, bitrate - 10)
            reasons["bitrate"] += f" Lowered because {lat.loss_pct:g}% of test packets were lost."
        elif lat.jitter_ms and lat.jitter_ms > 15:
            bitrate = max(15, bitrate - 5)
            reasons["bitrate"] += f" Lowered a little for unsteady latency (±{lat.jitter_ms:g} ms)."
        if lat.ping_ms and lat.ping_ms > 25:
            res = 720
            reasons["resolution"] = f"Ping is high ({lat.ping_ms:g} ms); 720p recovers faster from hiccups."

    if weak_cpu:
        res = 720
        reasons["resolution"] = "A 2-core CPU struggles with 1080p; 720p is smoother."
    reasons.setdefault("resolution", "1080p is the best a PS5 Remote Play stream offers.")
    reasons["fps"] = "60 fps for smooth motion."

    mtu = None
    if L.kind == "vpn":
        mtu = 1400
        reasons["mtu"] = "VPNs add headers; 1400 avoids fragmented packets."
    else:
        reasons["mtu"] = "Your network's default is fine."

    rec = StreamSettings(bitrate_mbps=bitrate, resolution=res, fps=fps, codec=codec, hw_decoder="auto", mtu=mtu).normalised()
    return Recommendation(rec, reasons, warnings)
