"""What happened during a stream: the numbers for the end-of-stream summary,
and a plain-language reason when it ended badly.

Fed from two places while the stream runs, neither of which adds work to the
stream itself:
  - the engine's status lines (PSRelay's engine prints one STATS line every
    5 s, plus CONNECTED / FIRST_FRAME / QUIT ...), read from its log pipe
  - the watchdog's state changes and its inbound-traffic samples
Summaries are kept in logs/sessions.jsonl (last 50) for the diagnostics report.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import app_dir, snap_bitrate

SESSIONS_FILE = "sessions.jsonl"
KEEP_SESSIONS = 200  # v2.2: the history page (was 50)


@dataclass
class Ending:
    kind: str  # "user" | "normal" | "console" | "network" | "error" | "crash"
    title: str
    detail: str = ""
    tip: str = ""

    def as_dict(self) -> dict:
        return {"kind": self.kind, "title": self.title, "detail": self.detail, "tip": self.tip}


# Reasons from libchiaki (session.c chiaki_quit_reason_string) and PSRelay's
# engine/watchdog, in plain words. First match wins.
REASONS: list[tuple[str, str, str, str, str]] = [
    # pattern, kind, title, detail, tip
    (r"you closed the stream", "user", "You ended the stream", "You closed the stream window.", ""),
    (r"registration using psn has failed|psn regist", "network", "The PSN handshake with your PS5 didn't complete",
     "PSN found your PS5, but its first reply over the new connection got lost. That's usually a brief network hiccup.",
     "PSRelay retries this by itself. If it keeps happening, restart the PS5's internet connection or use a cable."),
    (r"already in use", "error", "Remote Play is busy on your PS5",
     "Another device is already using Remote Play on this PS5.", "Close Remote Play on the other device, then connect again."),
    (r"remote play on console has crashed|rp_crash", "error", "Remote Play crashed on your PS5",
     "The PS5's Remote Play service stopped.", "Restart the PS5, then connect again."),
    (r"version mismatch", "error", "Your PS5 and PSRelay don't agree on the Remote Play version",
     "", "Update the PS5's system software, and PSRelay."),
    (r"connection to your ps5 broke", "network", "The connection to your PS5 dropped",
     "Nothing this PC sent reached the PS5 for a while (its packets still arrived here), so the PS5 closed the stream. PSRelay reconnects by itself.",
     "If it keeps happening, it's usually the route between the two networks. A cable on this side helps if you're on Wi-Fi."),
    (r"server shut(ting)? down", "console", "Your PS5 ended the stream",
     "It went into rest mode, was turned off, or Remote Play was stopped on it.", ""),
    (r"remote has disconnected", "console", "Your PS5 stopped the stream",
     "The PS5 closed the connection: it may have gone into rest mode or lost its network.", "Check the PS5 is on and connected, then connect again."),
    (r"connection refused", "error", "Your PS5 refused the connection",
     "It may be busy pairing with another device, or this PC's pairing was removed on the PS5.", "If this keeps happening, pair the PS5 again (press Up on home, then Add a PS5)."),
    (r"ctrl failed to connect|unknown ctrl error", "network", "Couldn't reach your PS5",
     "The PS5 didn't answer. It may be off, asleep without network wake-up, or a firewall is in the way.", "Check the PS5 is on, or in rest mode with Stay Connected to the Internet turned on."),
    (r"didn't answer through psn", "console", "Your PS5 didn't answer through PSN",
     "It isn't connected to the internet (check its cable or Wi-Fi), it's off, or it's in rest mode without Stay Connected to the Internet.",
     "Check the PS5's network cable or Wi-Fi first. Then PS5: Settings → System → Power Saving → Features Available in Rest Mode: turn on Stay Connected to the Internet and Enable Turning On PS5 from Network."),
    (r"took too long to send its details", "network", "Your PS5 took too long to send its details",
     "PSN found the PS5 and it answered, but the details the video needs didn't come in time.",
     "Try again: it usually works the next time."),
    (r"couldn't open a connection to it|blocking it", "network", "PSN couldn't connect you to your PS5",
     "PSN found the PS5, but a router or firewall on one side blocked the connection.", "Try another network (a phone hotspot often works), or turn on UPnP on the router at home."),
    (r"psn servers didn't answer in time", "network", "Sony's PSN servers were too slow to answer",
     "The connection to your PS5 was being set up through PSN, but Sony's servers didn't reply in time.", "Try again. If it keeps happening at a certain time of day, it's usually the route to Sony's servers from your internet provider."),
    (r"couldn't connect to your ps5 through psn", "network", "Couldn't connect to your PS5 through PSN",
     "PSN didn't complete the connection to your PS5.", "Try again. If it keeps failing, save a diagnostics report and share it."),
    (r"login pin", "error", "This PS5 asks for a login PIN",
     "The stream ended before the PIN was entered.", "Connect again and type the PIN you use to log in on the PS5."),
    (r"vulkan isn't available", "error", "Your graphics driver doesn't support Vulkan",
     "", "Update the graphics driver."),
    # v1.86: libchiaki quit with no reason ("Unknown") when the PS5 never
    # confirmed the switch to the stream (7 Dec, the internet losing 6-11%).
    (r"didn't confirm the start of the stream|couldn't send the start of the stream|failed while the stream was starting|^unknown$",
     "network", "The connection failed while the stream was starting",
     "Messages between this PC and your PS5 got lost while the stream was being set up.",
     "PSRelay retries by itself. If it keeps happening, your internet connection may be losing packets: restart the router, or try a cable or another network."),
    (r"stream stalled", "network", "The connection stopped delivering video",
     "No video arrived for a few seconds. That's usually Wi-Fi interference or a busy network.", "Use 5 GHz Wi-Fi or a cable, or choose Quality: Balanced (Settings → Picture)."),
    (r"no video arrived", "network", "The PS5 didn't start sending video",
     "The connection opened, but no picture followed.", "Check the PS5 is on and not busy with an update, then connect again."),
    (r"stopped responding", "crash", "The stream window froze",
     "", "If it happens again, save a diagnostics report and share it."),
    (r"stopped unexpectedly|exited unexpectedly", "crash", "The streaming engine crashed",
     "", "Save a diagnostics report (Settings → PSRelay) and share it, so it can be fixed."),
    (r"couldn't start", "error", "The stream couldn't start", "", ""),
]


VPN_WHY = "This PC is on a VPN, and a VPN can block the direct connection to your PS5"


# v2.30: the PS5 said so itself (the engine's BLOCKED line).
BLOCKED_WHY = "Your PS5 won't let Remote Play show what's on its screen. Cloud games and some video apps are blocked"


NO_REASON = "The stream ended with an error"


def explain(text: str) -> Ending:
    t = (text or "").strip()
    low = t.lower()
    for pat, kind, title, detail, tip in REASONS:
        if re.search(pat, low):
            return Ending(kind, title, detail or t, tip)
    return Ending("error", NO_REASON, t, "Save a diagnostics report (Settings → PSRelay) and share it.")


class RateCeilingWatch:
    """After a loss burst, the PS5's encoder can stay capped far below what it
    sent before, with no loss at all (2 Dec: 25-31 Mbps peaks, then a flat
    ~11 Mbps ceiling for good: a fuzzy picture in motion). A reconnect resets
    it. Fed the engine's STATS (every 5 s); says once per engine run when the
    picture is being held back."""

    BURST = 100          # frames lost within one STATS line: a loss burst
    QUIET_S = 120.0      # watch this long without loss after the burst
    DROP = 0.55          # peak now below 55% of the peak before = held back
    MIN_BEFORE = 15.0    # the stream had real headroom before (Mbps)
    MOTION = 3.0         # ignore static scenes (they need little bitrate anyway)

    def __init__(self):
        self.reset()

    def reset(self):
        self.peak_before = 0.0
        self.burst = False
        self.last_lost = None
        self.quiet = []      # mbps samples since the last loss, after a burst
        self.told = False

    def feed(self, st: dict) -> bool:
        """True exactly when it's time to tell the user."""
        mbps, lost = st.get("mbps"), st.get("net_lost")
        if mbps is None or lost is None:
            return False
        # The PS5's own target (v1.46 engines), when it reports one: unlike the
        # measured rate it doesn't dip in menus and quiet scenes.
        if st.get("ps_target", 0) > 0:
            mbps = st["ps_target"] / 1000.0
        delta = 0 if self.last_lost is None else lost - self.last_lost
        self.last_lost = lost
        if delta >= self.BURST:
            self.burst = True
            self.quiet = []
            return False
        if delta > 0:
            self.quiet = []  # still losing some: not settled yet
            return False
        if not self.burst:
            self.peak_before = max(self.peak_before, mbps)
            return False
        self.quiet.append(mbps)
        if self.told or len(self.quiet) * 5.0 < self.QUIET_S:
            return False
        recent = self.quiet[-int(self.QUIET_S / 5.0):]
        peak_now = max(recent)
        if self.peak_before >= self.MIN_BEFORE and self.MOTION < peak_now < self.peak_before * self.DROP:
            self.told = True
            return True
        return False


class TargetRecoveryWatch:
    """v1.64: bring the PS5's bitrate back up without the user reconnecting.

    After lasting loss the PS5 cuts its target, and once the network is fine
    again it doesn't climb back: 4 Dec 14:59, five minutes of zero loss at
    7.5 Mbps and later at 2.6 Mbps of the 40 asked, with only +-5% wobbles.
    No message asks it to raise the target; a fresh session starts it at the
    asked rate again. So when the target has stayed low with a clean network
    (no loss reported to the PS5, round trip back to normal) for 2 minutes,
    this says it's time, at a quiet moment (little video moving, e.g. a menu)
    so the few seconds of reconnecting land where they matter least; after
    10 minutes it doesn't wait for one. Fed the engine's STATS (every 5 s);
    says once per engine run (a fresh run starts at full rate).

    v1.81: not while the target is climbing back by itself. Since the loss
    reports stopped telling the PS5 about blips (v1.70/v1.71), it does climb:
    7 Dec 14:48 (v1.80, PSN) 8.4 -> 19.4 of 20 Mbps in 10 minutes, about +1 Mbps
    a minute, with no refresh. At 14:36 (v1.76) it was climbing the same way
    (10.1 -> 12.2 of 25 Mbps in 105 s) when the refresh fired; the fresh PSN
    connect then failed three times (the PS5 didn't answer, then a freeze, then
    a session request error) and the user lost about 4 minutes of play. A
    refresh through PSN costs 15-30 s of no picture at best, so it's kept for a
    target that is really stuck (4 Dec: +-5% wobbles for 5 minutes)."""

    LOW = 0.6          # target below 60% of the asked bitrate: held back
    CLEAN_S = 120.0    # low with a clean network this long before refreshing
    LATEST_S = 600.0   # ...and no longer than this waiting for a quiet moment
    QUIET_LINES = 2    # quiet: 2 STATS lines in a row (10 s) with little video
    RTT_RISE = 1.3     # round trip within 30% (+5 ms) of the run's lowest
    CLIMB = 0.025      # climbing: up 2.5% of the asked bitrate or more...
    CLIMB_LINES = 12   # ...over the last 12 STATS lines (60 s)

    def __init__(self, asked_kbps: int):
        self.asked_kbps = asked_kbps
        self.reset()

    def reset(self):
        self.low_s = 0.0
        self.quiet_lines = 0
        self.rtt_min = 0.0
        self.last_sent = None  # loss reports sent to the PS5 (v1.64 engines)
        self.last_lost = None  # else: network loss
        self.told = False
        self.targets = []      # the PS5's target over the last CLIMB_LINES lines

    def retry_later(self):
        """v1.86: the refresh was called off (this PC's internet was losing
        packets): watch a full window again before the next one."""
        self.told = False
        self.low_s = 0.0
        self.quiet_lines = 0

    def climbing(self) -> bool:
        """The PS5 is raising its target by itself (it will get there without a refresh)."""
        t = self.targets
        return len(t) > self.CLIMB_LINES and t[-1] - t[0] >= self.asked_kbps * self.CLIMB

    def feed(self, st: dict) -> bool:
        """True exactly when a fresh session would restore the bitrate."""
        target, mbps = st.get("ps_target", 0), st.get("mbps")
        if mbps is None:
            return False
        rtt = st.get("rtt_ms", 0.0)
        self.targets = (self.targets + [target])[-(self.CLIMB_LINES + 1):]
        if rtt > 0 and (self.rtt_min == 0 or rtt < self.rtt_min):
            self.rtt_min = rtt
        # Loss the PS5 was told about (v1.64 engines), else any network loss.
        if "loss_sent" in st:
            lossy = self.last_sent is not None and st["loss_sent"] > self.last_sent
            self.last_sent = st["loss_sent"]
        else:
            lost = st.get("net_lost", 0)
            lossy = self.last_lost is not None and lost > self.last_lost
            self.last_lost = lost
        rtt_ok = rtt <= 0 or self.rtt_min <= 0 or rtt <= self.rtt_min * self.RTT_RISE + 5
        low = target > 0 and self.asked_kbps > 0 and target < self.asked_kbps * self.LOW
        if self.told or not low or lossy or not rtt_ok:
            self.low_s = 0.0
            self.quiet_lines = 0
            return False
        self.low_s += 5.0
        # Quiet: well under what the PS5 allows now (menus, idle, a still scene).
        self.quiet_lines = self.quiet_lines + 1 if mbps < min(3.0, target / 2000.0) else 0
        if self.climbing():
            return False  # on its way back up: a reconnect would only interrupt it
        if self.low_s >= self.LATEST_S or (self.low_s >= self.CLEAN_S and self.quiet_lines >= self.QUIET_LINES):
            self.told = True
            return True
        return False


def _p90(vals: list) -> float | None:
    vals = sorted(v for v in vals if v)
    return round(vals[min(len(vals) - 1, int(len(vals) * 0.9))], 1) if len(vals) >= 6 else None


def _median(vals: list) -> float | None:
    vals = sorted(vals)
    return round(vals[len(vals) // 2], 1) if vals else None


def _avg_playing(stats: list[dict], key: str) -> float | None:
    """Average over samples with a picture: before the first frame (fps 0) the
    engine has no latency to report, only connection set-up."""
    vals = [s[key] for s in stats if key in s and s.get("fps", 0) > 0 and s[key] > 0]
    return round(sum(vals) / len(vals), 1) if vals else None


def parse_stats(line: str) -> dict | None:
    """'STATS fps=59.8 mbps=28.1 loss=0.0010 lost=3 rtt_ms=4.2 decode=hw res=1920x1080'."""
    if not line.startswith("STATS "):
        return None
    out = {}
    for part in line.split()[1:]:
        k, _, v = part.partition("=")
        if k in ("fps", "mbps", "loss", "rtt_ms", "jitter_ms", "pacing_ms", "draw_ms", "decode_ms", "pc_ms", "audio_q_ms", "rtt_start_ms",
                 "draw_max_ms"):
            try:
                out[k] = float(v)
            except ValueError:
                pass
        elif k in ("lost", "fec_fail", "hidden", "net_lost", "local_drop", "upscale", "skipped", "superseded", "unshown",
                   "audio_underrun", "audio_drop", "out_h", "ps_target", "audio_target_ms", "audio_gap_max_ms", "audio_q_min_ms",
                   "audio_concealed", "audio_late", "video_late", "loss_held", "loss_sent", "idr_asked", "frames_seen",
                   # v1.93: what PSRelay asked for, and each interval's worst moments
                   "asked_kbps", "decode_max_ms", "shown_gap_max_ms", "rx_gap_max_ms", "uplink_quiet_max_ms",
                   "uplink_resends_max", "overlay", "nav",
                   "generated",  # v1.94: frame generation's in-between pictures
                   "uneven"):  # v2.56: pictures Newest picture first showed a refresh late or not at all
            out[k] = int(v) if v.lstrip("-").isdigit() else 0
        elif k in ("decode", "res"):
            out[k] = v
    return out


_END_FIELD = re.compile(r'(\w+)=("[^"]*"|\S+)')


def parse_end(line: str) -> dict | None:
    """v1.93: the engine's END line, just before its QUIT: who ended the run
    and how the link looked at that moment.
    'END by="ps5: Server shutting down" code=0 uplink_resends=0
    uplink_last_ack_ms=310 rx_last_ms=12 shown_last_ms=40 rtt_ms=85.2 run_s=5210 text="..."'
    by's first word: user, app, engine, ps5, link, libchiaki or error."""
    if not line.startswith("END "):
        return None
    body, _, text = line[4:].partition(' text="')
    out: dict = {"text": text[:-1] if text.endswith('"') else text}
    for k, v in _END_FIELD.findall(body):
        if v.startswith('"'):
            out[k] = v.strip('"')
        else:
            try:
                out[k] = float(v) if "." in v else int(v)
            except ValueError:
                out[k] = v
    by = str(out.get("by", ""))
    out["who"] = by.split(":", 1)[0].strip() or "unknown"
    # The PS5 closed the stream while what was sent from here still got
    # through (fewer resends than the link watch's 3, or an ack under 2 s
    # ago): it was the PS5's own doing (rest mode, off, Remote Play
    # stopped), not a one-way blackout.
    if out["who"] == "ps5":
        ack = out.get("uplink_last_ack_ms", -1)
        out["uplink_ok"] = out.get("uplink_resends", 0) < 3 or (isinstance(ack, (int, float)) and 0 <= ack < 2000)
    return out


LATENCY_STAGES = ("total", "net", "queue", "decode", "wait", "pace", "draw", "swap")


def parse_latency(line: str) -> dict | None:
    """v1.71: 'LATENCY n=300 skipped=0 total=31.2/38.0/52.4 net=4.1/9.8/20.0 ...':
    per stage, the median / 95th percentile / worst of one 5 s window, in ms."""
    if not line.startswith("LATENCY "):
        return None
    out: dict = {}
    for part in line.split()[1:]:
        k, _, v = part.partition("=")
        if k in ("n", "skipped"):
            out[k] = int(v) if v.isdigit() else 0
        elif k in LATENCY_STAGES:
            try:
                p50, p95, worst = (float(x) for x in v.split("/"))
            except ValueError:
                continue
            out[k] = (p50, p95, worst)
    return out if "total" in out else None


def parse_lattest(line: str) -> dict | None:
    """v1.71: 'LATTEST press_to_frame_ms=96.0 press_to_screen_ms=121.5 pc_ms=25.5 bytes=18000'."""
    if not line.startswith("LATTEST "):
        return None
    out = {}
    for part in line.split()[1:]:
        k, _, v = part.partition("=")
        try:
            out[k] = float(v)
        except ValueError:
            pass
    return out if "press_to_screen_ms" in out else None


def latency_summary(windows: list[dict], tests: list[dict]) -> dict | None:
    """The stream's latency on this PC (first packet -> picture handed to the
    display), per stage: the middle of the 5 s medians and of the 95th
    percentiles, and the worst frame. Plus the latency test's button-to-picture
    results, when it was on."""
    windows = [w for w in windows if w.get("n", 0) > 0]
    if not windows and not tests:
        return None
    out: dict = {}
    if windows:
        out["frames"] = sum(w["n"] for w in windows)
        out["stages_p50_ms"] = {s: _median([w[s][0] for w in windows if s in w]) for s in LATENCY_STAGES}
        out["stages_p95_ms"] = {s: _median([w[s][1] for w in windows if s in w]) for s in LATENCY_STAGES}
        out["total_p50_ms"] = out["stages_p50_ms"]["total"]
        out["total_p95_ms"] = out["stages_p95_ms"]["total"]
        out["total_worst_ms"] = round(max(w["total"][2] for w in windows), 1)
    if tests:
        scr = [x["press_to_screen_ms"] for x in tests]
        out["test"] = {
            "presses": len(tests),
            "press_to_screen_ms": _median(scr),
            "press_to_screen_min_ms": round(min(scr), 1),
            "press_to_screen_max_ms": round(max(scr), 1),
            "press_to_frame_ms": _median([x.get("press_to_frame_ms", 0) for x in tests]),
            "pc_ms": _median([x.get("pc_ms", 0) for x in tests]),
        }
    return out


@dataclass
class StreamReport:
    console: str
    engine: str = "chiaki"
    route: str = "home"
    settings: dict = field(default_factory=dict)
    started: float = field(default_factory=time.time)
    first_frame: float | None = None
    ended: float | None = None
    stats: list[dict] = field(default_factory=list)
    run_start: int = 0  # where the current engine run's samples begin in stats
    kbps: list[float] = field(default_factory=list)
    quit_code: int | None = None
    quit_text: str = ""
    auto_refreshes: int = 0  # v1.64: fresh sessions PSRelay started to restore the bitrate
    faults: list[str] = field(default_factory=list)
    recoveries: int = 0  # every new try, also the ones before the first picture
    dropped: int = 0  # v2.51: times a stream that was playing dropped (however many tries it took to come back)
    user_stopped: bool = False
    final_state: str = ""
    final_reason: str = ""
    audio: str = ""
    pads: list[str] = field(default_factory=list)
    controller_reconnects: int = 0
    mic_uses: int = 0  # times the microphone was turned on
    mic_missing: bool = False  # an unmute found no microphone
    quit_history: list[str] = field(default_factory=list)  # v1.69: why each engine run ended (non-zero codes)
    _run_pads: list = field(default_factory=list)
    blocked: bool = False  # this run: the PS5 won't share what's on its screen
    _base: dict = field(default_factory=dict)
    _last: dict = field(default_factory=dict)
    wifi: str = ""  # Wi-Fi performance mode, as applied
    wifi_band: str | None = None  # "2.4 GHz" / "5 GHz" / ..., when on Wi-Fi
    latency: list[dict] = field(default_factory=list)  # v1.71: LATENCY windows (5 s each)
    latency_tests: list[dict] = field(default_factory=list)  # v1.71: latency test results (LATTEST)
    end: dict | None = None  # v1.93: the last engine run's END line (who ended it, the link at that moment)
    ends: list[dict] = field(default_factory=list)  # v1.93: every run's END, oldest first
    crashes: list[str] = field(default_factory=list)  # v2.33: the engine's CRASH lines: what and where (engine/crash.h)
    stopped_by: str = ""  # v1.93: what in PSRelay ended the stream (Disconnect, Control Center, quit ...)
    network: dict = field(default_factory=dict)  # v1.93: {"kind": "wired"|"wifi"|"other", "link_mbps": ...}
    vpn_worked: bool = False  # v2.27: a picture came while this PC was on a VPN
    uplink_stalls: int = 0  # v1.93: times nothing sent from here was acknowledged for 2+ s
    stat_times: list[float] = field(default_factory=list)  # v2.2: when each STATS sample came (for the timeline)
    marks: list[float] = field(default_factory=list)  # v2.40: moments the player marked
    drops: list[list] = field(default_factory=list)  # v2.2: [start, end or None] of each reconnect

    # ---- feeding -----------------------------------------------------------
    # Counters the engine keeps from the start of its run. A reconnect starts
    # a new engine run at zero, so the summary adds the runs together.
    RUN_TOTALS = ("lost", "net_lost", "local_drop", "fec_fail", "hidden", "skipped", "superseded", "unshown",
                  "audio_underrun", "audio_drop", "audio_concealed", "audio_late")

    def feed_line(self, line: str) -> None:
        line = line.strip()
        if line.startswith("AUTOREFRESH"):  # v1.64: PSRelay restored the PS5's bitrate with a fresh session
            self.auto_refreshes += 1
            return
        if line.startswith("READY"):  # a new engine run
            # Its own reason for ending, not the previous run's (a recovered
            # earlier drop mustn't be blamed for a later failure).
            self.quit_code, self.quit_text = None, ""
            self._run_pads = []
            self.blocked = False
            self.run_start = len(self.stats)  # this run's first STATS sample (auto bitrate's drop rule)
            self._base = {k: self._base.get(k, 0) + self._last.get(k, 0) for k in self.RUN_TOTALS}
            self._last = {}
            return
        if line.startswith("CRASH code="):
            self.crashes.append(line[6:])
            return
        if line == "MARK":  # v2.40: "Mark this" in the Control Center
            self.marks.append(time.time())
            return
        if line.startswith("BLOCKED "):
            self.blocked = line[8:].strip() == "1"
            return
        end = parse_end(line)
        if end is not None:
            self.end = end
            self.ends.append(end)
            del self.ends[:-50]
            return
        if line.startswith("[psrelay] uplink: nothing sent"):
            self.uplink_stalls += 1
            return
        lat = parse_latency(line)
        if lat is not None:
            self.latency.append(lat)
            del self.latency[:-8640]
            return
        lt = parse_lattest(line)
        if lt is not None:
            self.latency_tests.append(lt)
            del self.latency_tests[:-1000]
            return
        st = parse_stats(line)
        if st is not None:
            for k in self.RUN_TOTALS:
                if k in st:
                    self._last[k] = st[k]
                    st[k] += self._base.get(k, 0)
            self.stats.append(st)
            self.stat_times.append(time.time())
            self.run_start = max(0, self.run_start - max(0, len(self.stats) - 8640))  # it moves with the trim
            del self.stats[:-8640]  # 12 hours of 5 s samples (an hour cut long streams short)
            del self.stat_times[:-8640]
        elif line.startswith("FIRST_FRAME"):
            self.vpn_worked = self.vpn_worked or self.network.get("kind") == "vpn"
            if self.first_frame is None:
                self.first_frame = time.time()
        elif line.startswith("QUIT "):
            parts = line.split(" ", 2)
            try:
                self.quit_code = int(parts[1])
            except (IndexError, ValueError):
                self.quit_code = None
            self.quit_text = parts[2] if len(parts) > 2 else ""
            if self.quit_code not in (None, 0) and self.quit_text:
                self.quit_history.append(self.quit_text)
                del self.quit_history[:-50]
        elif line.startswith("AUDIO "):
            self.audio = line[6:]
        elif line.startswith("MIC "):  # the microphone to the PS5: on / muted / none (no input device)
            what = line[4:].strip()
            self.mic_uses += what == "on"
            self.mic_missing |= what == "none"
        elif line.startswith("PAD "):
            # Each engine run opens the controllers again: only a second
            # PAD line within one run means the controller reconnected.
            name = line[4:]
            if name in self._run_pads:
                self.controller_reconnects += 1
            self._run_pads.append(name)
            self.pads.append(name)
            del self.pads[:-16]

    def on_watchdog(self, state: str, reason: str, kbps: float, recoveries: int) -> None:
        # PSRelay's engine says when the first picture is shown (FIRST_FRAME);
        # "streaming" alone isn't proof of a picture (v1.35: a 1440p attempt
        # the PS5 refused was summarised as 1 min 41 s played, grade Fair).
        if state == "streaming" and self.first_frame is None and self.engine != "psrelay":
            self.first_frame = time.time()
        if state == "streaming" and kbps > 0:
            self.kbps.append(kbps)
            del self.kbps[:-3600]
        if state == "recovering":
            self.faults.append(reason)
            if self.first_frame and (not self.drops or self.drops[-1][1] is not None):
                self.dropped += 1
                self.drops.append([time.time(), None])
                del self.drops[:-100]
        if state == "streaming" and self.drops and self.drops[-1][1] is None:
            self.drops[-1][1] = time.time()
        self.recoveries = max(self.recoveries, recoveries)
        if state in ("stopped", "failed"):
            self.final_state, self.final_reason = state, reason
            self.ended = self.ended or time.time()

    # ---- results -----------------------------------------------------------
    def timeline(self, cap: int = 720) -> dict | None:
        """v2.2: one value a minute from the first picture: Mbps received, the
        PS5's aim (Mbps), fps, round trip (ms) and frames lost in that minute,
        plus each reconnect (seconds in, and how long it took). None before a
        picture. Long streams merge minutes so it stays at most `cap` long."""
        if not self.first_frame or not self.stats or len(self.stat_times) != len(self.stats):
            return None
        t0 = self.first_frame
        end = self.ended or time.time()
        n = max(1, int((end - t0) // 60) + 1)
        step = max(1, -(-n // cap))  # minutes per point
        n = -(-n // step)
        acc = [{"mbps": [], "aim": [], "fps": [], "rtt": [], "lost": None, "lost0": None} for _ in range(n)]
        for st, t in zip(self.stats, self.stat_times):
            i = int((t - t0) // (60 * step))
            if i < 0 or i >= n:
                continue
            a = acc[i]
            if st.get("mbps") is not None:
                a["mbps"].append(st["mbps"])
            if st.get("ps_target", 0) > 0:
                a["aim"].append(st["ps_target"] / 1000.0)
            if st.get("fps", 0) > 0:
                a["fps"].append(st["fps"])
            if st.get("rtt_ms"):
                a["rtt"].append(st["rtt_ms"])
            if "lost" in st:
                a["lost0"] = st["lost"] if a["lost0"] is None else a["lost0"]
                a["lost"] = st["lost"]

        def avg(v: list) -> float | None:
            return round(sum(v) / len(v), 1) if v else None

        out = {"step_min": step, "mbps": [], "aim": [], "fps": [], "rtt": [], "lost": []}
        prev = 0
        for a in acc:
            for k in ("mbps", "aim", "fps", "rtt"):
                out[k].append(avg(a[k]))
            if a["lost"] is None:
                out["lost"].append(None)
            else:
                out["lost"].append(max(0, int(a["lost"] - min(prev, a["lost0"]))))
                prev = a["lost"]
        out["drops"] = [{"at_s": round(d[0] - t0), "len_s": round((d[1] or end) - d[0])} for d in self.drops if d[0] >= t0]
        out["marks"] = [round(t - t0) for t in self.marks if t >= t0]
        return out

    @property
    def played(self) -> bool:
        return self.first_frame is not None

    def _earlier(self) -> str:
        """v1.69: what ended the earlier runs. The summary named only the last
        failure ("didn't answer through PSN"), which hid that the picture had
        frozen three times before it (5 Dec)."""
        earlier = self.quit_history[:-1] if self.quit_history and self.quit_history[-1] == self.quit_text else list(self.quit_history)
        if not earlier:
            return ""
        counts: dict[str, int] = {}
        for t in earlier:
            title = explain(t).title
            counts[title] = counts.get(title, 0) + 1
        parts = [f"{title} ({n}\u00d7)" if n > 1 else title for title, n in counts.items()]
        return " Before that: " + "; ".join(parts) + "."

    def vpn_blocked(self) -> bool:
        """The connection failed on a VPN that never carried a picture. The
        20 and 21 Dec logs: 0 of 20 connections through one reached a picture,
        and the messages blamed a router."""
        return (self.network.get("kind") == "vpn" and self.route == "away" and not self.vpn_worked and self.quit_code not in (None, 0)
                and (explain(self.quit_text).kind == "network" or "stream connection" in self.quit_text.lower()))

    def ending(self) -> Ending:
        if self.user_stopped:
            return Ending("user", "You ended the stream")
        if self.blocked and self.final_state == "failed":
            return Ending("console", "Your PS5 is blocking Remote Play", BLOCKED_WHY + ".", "Close the game or app on the PS5, then connect again.")
        # The engine's own reason is the most precise one.
        if self.quit_code not in (None, 0) and self.quit_text:
            e = explain(self.quit_text)
            if self.vpn_blocked():
                e = Ending("network", "Couldn't connect through your VPN", VPN_WHY + ".", "Turn the VPN off, then connect again.")
            if self.final_state == "failed" and self.recoveries:
                e.detail = f"{e.detail} PSRelay tried to reconnect {self.recoveries} times.{self._earlier()}".strip()
            return e
        if self.final_state == "failed":
            e = explain(self.final_reason)
            if "gave up" in self.final_reason.lower() and self.recoveries:
                e.detail = f"{e.detail} PSRelay tried to reconnect {self.recoveries} times.{self._earlier()}".strip()
            return e
        if self.quit_code == 0 and self.quit_text and "stopped" not in self.quit_text.lower():
            e = explain(self.quit_text)
            if e.kind == "console" and self.end and self.end.get("who") == "ps5" and self.end.get("uplink_ok"):
                # v1.93: the END line shows the link was fine to the end.
                e.detail = (e.detail + " PSRelay's packets were still reaching it right up to the end, "
                            "so this wasn't a network drop.").strip()
            return e
        return Ending("normal", "The stream ended", "The streaming engine closed normally (for example, the PS5 went into rest mode).")

    def summary(self) -> dict:
        end = self.ended or time.time()
        played_s = max(0.0, end - self.first_frame) if self.first_frame else 0.0
        # Samples with a picture: before the first frame (and while
        # reconnecting) the engine reports fps 0, which isn't dropped frames.
        playing = [s for s in self.stats if s.get("fps", 0) > 0]
        fps = [s["fps"] for s in playing]
        mbps = [s["mbps"] for s in self.stats if s.get("mbps")]
        loss = [s["loss"] for s in playing if "loss" in s]
        minutes = max(played_s / 60.0, 1 / 6)
        rtt = [s["rtt_ms"] for s in self.stats if s.get("rtt_ms")]
        last = self.stats[-1] if self.stats else {}
        target_fps = int(self.settings.get("fps") or 60)
        avg_mbps = (sum(mbps) / len(mbps)) if mbps else ((sum(self.kbps) / len(self.kbps) / 1000) if self.kbps else None)
        s = {
            "console": self.console,
            "engine": self.engine,
            "route": self.route,
            "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started)),
            "played_s": round(played_s),
            "connect_s": round(self.first_frame - self.started, 1) if self.first_frame else None,
            "settings": self.settings,
            "fps_avg": round(sum(fps) / len(fps), 1) if fps else None,
            "fps_min": round(min(fps), 1) if fps else None,
            "fps_target": target_fps,
            "mbps_avg": round(avg_mbps, 1) if avg_mbps is not None else None,
            # The busiest scenes: what the PS5 actually sends at most.
            "mbps_p90": _p90([x.get("mbps") for x in self.stats if x.get("fps", 0) > 0 and x.get("mbps")]),
            # Each STATS line carries a 0.2 s snapshot of loss: the average says
            # how the network was; one bad snapshot isn't a lossy stream.
            "loss_avg_pct": round(sum(loss) / len(loss) * 100, 2) if loss else None,
            "loss_max_pct": round(max(loss) * 100, 2) if loss else None,
            "rtt_ms": round(sum(rtt) / len(rtt), 1) if rtt else None,  # average over the stream (live since v1.60)
            "frames_lost": int(last.get("lost", 0)) if last else None,
            "net_lost": int(last["net_lost"]) if "net_lost" in last else None,
            "audio_underruns": int(last["audio_underrun"]) if "audio_underrun" in last else None,
            # The audio cushion at the end (v1.51: 40 ms, more after dropouts), and its highest.
            "audio_target_ms": int(last["audio_target_ms"]) if "audio_target_ms" in last else None,
            "audio_target_max_ms": max((x["audio_target_ms"] for x in self.stats if "audio_target_ms" in x), default=None),
            # "Upscale to": the size the picture was built at in the end (after any step-down), 0 = the screen's.
            "upscaled_to": int(last["out_h"]) if "out_h" in last else None,
            # What the PS5 said it was aiming for (kbps -> Mbps), middle of the stream and lowest while playing.
            "ps_target_mbps": _median([x["ps_target"] / 1000.0 for x in self.stats if x.get("ps_target", 0) > 0]),
            "ps_target_min_mbps": (round(min(x["ps_target"] for x in self.stats if x.get("fps", 0) > 0 and x.get("ps_target", 0) > 0) / 1000.0, 1)
                                   if any(x.get("fps", 0) > 0 and x.get("ps_target", 0) > 0 for x in self.stats) else None),
            "auto_refreshes": self.auto_refreshes,
            "audio_dropped": int(last["audio_drop"]) if "audio_drop" in last else None,
            # 10 ms sound frames that never arrived in time and were filled in by Opus (v1.53).
            "audio_concealed": int(last["audio_concealed"]) if "audio_concealed" in last else None,
            "audio_late": int(last["audio_late"]) if "audio_late" in last else None,
            "local_dropped": int(last["local_drop"]) if "local_drop" in last else None,
            "unrepaired_per_min": round(int(last.get("fec_fail", 0)) / minutes, 2) if last and self.first_frame else None,
            "draw_ms": round(sum(s.get("draw_ms", 0) for s in playing) / len(playing), 1) if playing and "draw_ms" in last else None,
            # Latency on this PC: network arrival -> decoded, and -> on its way to the display.
            "decode_ms": _avg_playing(self.stats, "decode_ms") if "decode_ms" in last else None,
            "pc_ms": _avg_playing(self.stats, "pc_ms") if "pc_ms" in last else None,
            "jitter_ms": round(max(s.get("jitter_ms", 0) for s in self.stats), 1) if self.stats else None,
            "pacing_ms": round(sum(s.get("pacing_ms", 0) for s in playing) / len(playing), 1) if playing else None,
            "fec_failures": int(last.get("fec_fail", 0)) if last else None,
            "frames_hidden": int(last.get("hidden", 0)) if last else None,
            "decode": last.get("decode"),
            "resolution": last.get("res"),
            "reconnects": self.dropped,
            "faults": self.faults[-10:],
            "audio": self.audio,
            # v1.71: where each frame's time went on this PC, and button-to-picture tests.
            "latency": latency_summary(self.latency, self.latency_tests),
            "wifi": self.wifi,
            "wifi_band": self.wifi_band,
            "controllers": list(dict.fromkeys(self.pads)),
            "controller_reconnects": self.controller_reconnects,
            "mic": {"turned_on": self.mic_uses, "none_found": self.mic_missing},
            "quit": {"code": self.quit_code, "text": self.quit_text} if self.quit_code is not None else None,
            # v1.93: who ended the last run and how the link looked then; who
            # ended the others (reconnects); what in PSRelay stopped the stream.
            "end": self.end,
            "ends_by": [e.get("who") for e in self.ends[-20:]],
            "stopped_by": self.stopped_by or None,
            "crashes": self.crashes[-10:],
            "network": self.network or None,
            # v1.93: the worst moments of the stream, which the averages hide.
            "worst": _worst(self.stats),
            "uplink_stalls": self.uplink_stalls,
            "asked_mbps": round(last["asked_kbps"] / 1000.0, 1) if last.get("asked_kbps") else None,
            "final": {"state": self.final_state, "reason": self.final_reason},
            "played": self.played,
            "ending": self.ending().as_dict(),
            # v2.2: the stream minute by minute (summary chart, home tiles).
            "timeline": self.timeline(),
        }
        s["wifi_pauses"] = wifi_pauses(self.stats, self.network)
        s["grade"], s["tips"] = grade(s)
        s["fix"] = suggested_fix(s)
        s["cause"] = cause(s)
        return s


def as_now(s: dict) -> dict:
    """v2.51: a stream from the history, judged as streams are judged now. Up to
    v2.50 a try that failed before the first picture counted as a reconnect,
    and a stream of a minute got a grade."""
    drops = (s.get("timeline") or {}).get("drops")
    if s.get("played_s") and isinstance(drops, list) and len(drops) < min(100, s.get("reconnects") or 0):
        s = {**s, "reconnects": len(drops)}
        s["grade"] = grade(s)[0]
    return {**s, "grade": TOO_SHORT} if too_short(s) else s


def wifi_pauses(stats: list[dict], network: dict | None) -> bool:
    """v2.54: deliveries that pause in quiet scenes but not in busy ones: this
    PC's Wi-Fi saving power, most likely, and not the bitrate."""
    if (network or {}).get("kind") != "wifi":
        return False
    seen = [(s["mbps"], s["audio_gap_max_ms"] >= 80) for s in stats if "mbps" in s and "audio_gap_max_ms" in s]
    quiet, busy = [p for m, p in seen if m < 10], [p for m, p in seen if m >= 20]
    if min(len(quiet), len(busy)) < 12:  # a minute of each
        return False
    share = sum(quiet) / len(quiet)
    return share >= 0.2 and share >= 4 * sum(busy) / len(busy)


def _worst(stats: list[dict]) -> dict | None:
    """v1.93: the slowest frame to decode and to draw, the longest wait between
    two pictures on screen, the longest gap with no video from the PS5 and the
    longest the PS5 left what was sent from here unacknowledged."""
    keys = ("decode_max_ms", "draw_max_ms", "shown_gap_max_ms", "rx_gap_max_ms", "uplink_quiet_max_ms")
    out = {k: max((s[k] for s in stats if k in s), default=None) for k in keys}
    if all(v is None for v in out.values()):
        return None
    # How often a picture waited over 100 ms (a visible stutter), per STATS line.
    out["stutter_intervals"] = sum(1 for s in stats if s.get("shown_gap_max_ms", 0) >= 100 and s.get("fps", 0) > 0)
    return out


GRADE_MIN_S = 300  # v2.51: a shorter stream says too little for a grade or advice
TOO_SHORT = "Short"


def too_short(s: dict) -> bool:
    t = s.get("played_s")
    return bool(s.get("played", True)) and t is not None and 0 < t < GRADE_MIN_S


def suggested_fix(s: dict) -> dict | None:
    """The one setting change the summary offers as a button (v1.42), matching
    its tips: {"label": ..., "stream": {setting: value}}, or None."""
    st = s.get("settings") or {}
    if not s.get("played") or too_short(s):
        return None
    p90, want = s.get("mbps_p90"), st.get("bitrate_mbps")
    loss, upm = s.get("loss_avg_pct") or 0, s.get("unrepaired_per_min") or 0
    if p90 and want and want >= 20 and p90 < want * 0.6 and (loss > 0.5 or upm > 0.2) and not s.get("wifi_pauses"):
        to = snap_bitrate(p90)  # a Bitrate choice, so the button says what it saves
        if to < want:
            return {"label": f"Set bitrate to {to} Mbps", "stream": {"bitrate_mbps": to}}
    local, net = s.get("local_dropped") or 0, s.get("net_lost") or 0
    if local > 30 and local > net:
        return {"label": "Use the Sharp scaler", "stream": {"upscale": "sharp"}}
    if st.get("codec") == "h264":
        return {"label": "Switch to HEVC", "stream": {"codec": "h265"}}
    return None


WIFI_PAUSES_TIP = "Plug this PC in and turn battery saver off, or use a cable."


def cause(s: dict) -> dict | None:
    """v2.40: where a stream that wasn't smooth most likely went wrong, for the
    summary's picture: {"part": "device" | "wifi" | "home" | "internet", "why",
    "tip"}. None when it was fine or nothing measured points at one place."""
    if not s.get("played_s") or too_short(s):
        return None
    lost = max(s.get("loss_avg_pct") or 0, 0)
    upm, drops = s.get("unrepaired_per_min") or 0, s.get("reconnects") or 0
    local, net = s.get("local_dropped") or 0, s.get("net_lost") or 0
    if s.get("decode") == "sw":
        return {"part": "device", "why": "Video was decoded without the graphics chip", "tip": "Close other apps that play video, then connect again."}
    if local > 30 and local > net:
        return {"part": "device", "why": "Drawing fell behind on this PC", "tip": "Set Sharpening & scaling to Sharp."}
    if lost <= 0.5 and upm <= 0.2 and not drops:
        return None
    if s.get("wifi_band") == "2.4 GHz":
        return {"part": "wifi", "why": "This PC was on slow 2.4 GHz Wi-Fi", "tip": "Use your router's 5 GHz Wi-Fi, or a cable."}
    if s.get("wifi_pauses"):
        return {"part": "wifi", "why": "Your Wi-Fi kept pausing in quiet scenes", "tip": WIFI_PAUSES_TIP}
    if s.get("route") == "away":
        return {"part": "internet", "why": "Packets went missing between here and your PS5's home", "tip": "Try a lower bitrate, or play at a quieter hour."}
    kind = (s.get("network") or {}).get("kind")
    if kind == "wifi":
        return {"part": "wifi", "why": "Packets went missing on your Wi-Fi", "tip": "Sit closer to the router, or use a cable."}
    if kind == "wired":
        return {"part": "home", "why": "This PC is on a cable, so it was likely the PS5's own Wi-Fi", "tip": "Connect the PS5 to the router with a cable."}
    return None


# Settings whose change the summary follows up on, one stream later.
FOLLOWED = ("bitrate_mbps", "resolution", "fps", "codec", "upscale", "fsr_sharpness", "recovery", "present", "newest", "pacing", "frame_gen", "wifi_mode", "hw_decoder")


def compared(s: dict, earlier: list[dict]) -> dict | None:
    """v2.40: did a changed setting help? Against the last stream of 5 minutes
    or more on the same PS5 and route, when one or two settings differ:
    {"changed": [[key, was, now]], "lost": [was, now] frames a minute,
    "verdict": "better" | "worse" | "same"}. One stream each: a hint, not proof."""
    def ok(x):
        return (x.get("played_s") or 0) >= GRADE_MIN_S and x.get("frames_lost") is not None

    if not ok(s):
        return None
    was = next((x for x in reversed(earlier) if ok(x) and x.get("console") == s.get("console") and x.get("route") == s.get("route")), None)
    if was is None:
        return None
    a, b = was.get("settings") or {}, s.get("settings") or {}
    changed = [[k, a[k], b[k]] for k in FOLLOWED if k in a and k in b and a[k] != b[k]]
    if not 1 <= len(changed) <= 2:
        return None
    lost = [round(x["frames_lost"] / (x["played_s"] / 60), 1) for x in (was, s)]
    gap, dropped = lost[0] - lost[1], (was.get("reconnects") or 0) - (s.get("reconnects") or 0)
    big = abs(gap) >= max(1.0, 0.3 * max(lost))
    verdict = ("better" if gap > 0 else "worse") if big else "better" if dropped > 0 else "worse" if dropped < 0 else "same"
    return {"changed": changed, "lost": lost, "verdict": verdict}


def grade(s: dict) -> tuple[str, list[str]]:
    """Excellent / Good / Fair / Poor, with what to change if it wasn't great."""
    if too_short(s):
        return TOO_SHORT, []
    tips: list[str] = []
    score = 100.0
    fps, tgt = s.get("fps_avg"), s.get("fps_target") or 60
    if fps is not None and tgt:
        ratio = fps / tgt
        score -= max(0.0, (0.98 - ratio)) * 150
        if ratio < 0.9:
            tips.append("Frames were dropped. Try 5 GHz Wi-Fi or a cable, or a lower bitrate.")
    loss = s.get("loss_avg_pct")
    if loss is None and s.get("loss_avg_pct", "absent") == "absent":
        loss = s.get("loss_max_pct")  # summaries from before v1.21
    if loss is not None and loss > 1:
        score -= min(40.0, loss * 4)
        tips.append(f"{loss:g}% of packets were lost on average. That's the network: Wi-Fi interference, distance, or a busy connection.")
    upm = s.get("unrepaired_per_min")
    if upm is not None and upm > 0.2:
        score -= min(25.0, upm * 20)
        tips.append(f"{upm:g} frames a minute couldn't be repaired and needed a fresh keyframe (a short freeze each). "
                    + (WIFI_PAUSES_TIP if s.get("wifi_pauses") else "Away from home, a lower bitrate (20-25 Mbps) and HEVC make that rarer."))
    local, net = s.get("local_dropped") or 0, s.get("net_lost") or 0
    if local > 30 and local > net:
        score -= 10
        tips.append(f"{local} frames were dropped on this PC because drawing fell behind. Set Sharpening & scaling to Sharp or Off, "
                    "and avoid opening other windows over the stream.")
    if (s.get("settings") or {}).get("codec") == "h264" and s.get("played"):
        tips.append("H.264 from the PS5 comes in more slices than the decoder is built for, which can show as artifacts. "
                    "HEVC (Settings → Picture → More picture settings) avoids that and looks sharper at the same bitrate.")
    if s.get("wifi_band") == "2.4 GHz":
        score -= 5
        tips.append("This PC was on 2.4 GHz Wi-Fi, which is slower and more crowded than 5 GHz. "
                    "Connect to your router's 5 GHz network (often the same name with 5G), or use a cable.")
    if s.get("reconnects"):
        score -= 15 * s["reconnects"]
        tips.append("The stream reconnected during play. A steadier connection (cable or 5 GHz) helps most.")
    p90, want = s.get("mbps_p90"), (s.get("settings") or {}).get("bitrate_mbps")
    lossy = (loss or 0) > 0.5 or (upm or 0) > 0.2
    if p90 and want and want >= 20 and p90 < want * 0.6 and lossy and not s.get("wifi_pauses"):
        tips.append(f"The PS5 sent at most about {p90:g} Mbps (bitrate set to {want} Mbps) and packets were lost. "
                    f"Setting the bitrate to about {snap_bitrate(p90)} Mbps makes its bursts smaller, "
                    "so fewer are lost, with no loss of picture.")
    ur = s.get("audio_underruns")
    if ur and s.get("played_s") and ur / max(1.0, s["played_s"] / 60) > 2:
        tips.append("Sound ran out a few times a minute (packets lost or late on the network). PSRelay kept a bigger "
                    "sound cushion after each one; a steadier connection (cable or 5 GHz) helps most.")
    if s.get("decode") == "sw":
        score -= 10
        tips.append("Video was decoded in software, not on the graphics chip. Close any other streaming app "
                    "that may be holding the video decoder; if that isn't it, updating the graphics driver usually helps.")
    rtt = s.get("rtt_ms")
    if rtt is not None and rtt > 40:
        score -= 10
        tips.append(f"Round trip to the PS5 averaged {rtt:g} ms. Through PSN that's normal; at home, try a cable.")
    if not s.get("played"):
        return "None", tips
    g = "Excellent" if score >= 90 else "Good" if score >= 75 else "Fair" if score >= 55 else "Poor"
    return g, tips


# ---- history -----------------------------------------------------------------
def sessions_path() -> Path:
    return app_dir() / "logs" / SESSIONS_FILE


def save(summary: dict, path: Path | None = None) -> None:
    path = path or sessions_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lines.append(json.dumps(summary, ensure_ascii=True))
    # v2.16: written beside it, then swapped in, so a crash or power cut mid-write
    # never leaves the history empty or cut short.
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(lines[-KEEP_SESSIONS:]) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def recent(n: int = 5, path: Path | None = None) -> list[dict]:
    path = path or sessions_path()
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines()[-n:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def connect_times(sessions: list[dict], last: int = 5) -> dict:
    """v1.92: console name -> median seconds to the first frame over its last
    `last` connects that reached one (the connecting screen's estimate). v2.51:
    {"home": s, "away": s}, as PSN takes several times longer than home."""
    per: dict[tuple[str, str], list[float]] = {}
    for sm in sessions:
        c, t = sm.get("console"), sm.get("connect_s")
        if isinstance(c, str) and isinstance(t, (int, float)) and 0 < t < 300:
            per.setdefault((c, "away" if sm.get("route") == "away" else "home"), []).append(float(t))
    out: dict[str, dict[str, int]] = {}
    for (c, route), v in per.items():
        out.setdefault(c, {})[route] = max(1, round(_median(v[-last:])))
    return out
