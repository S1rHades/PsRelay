"""Auto bitrate (v1.69): stream at the highest rate this connection holds.

The Bitrate setting is the most PSRelay asks the PS5 for. With Auto bitrate on,
PSRelay learns, per console and per route (home network / through PSN), the
rate that streams without dropping, and asks for that instead:

* a network drop mid-stream (the stream played, then stalled and had to
  reconnect) steps the rate down at once, for that reconnect and the next
  streams. A drop is the expensive failure (seconds of black and a new
  session), so it is answered straight away. v1.71: down to near what the
  stream actually carried before the drop (its busiest 5 s in the last two
  minutes, plus a quarter), when that is lower than one step: 6 Dec, a 40
  Mbps stream that carried 9-16 Mbps dropped and reconnected at 35, then at
  30, each time asking for twice what the link had shown it could carry.
  v1.72: only when loss built up while pictures still came (the 14:17
  spiral). A sudden cliff (the link falls to ~1 Mbps within a second, at any
  bitrate: 6 Dec 15:12 and 15:14 with v1.71) keeps the rate: stepping down
  30 -> 25 -> 20 there cost picture quality and prevented nothing;
* a stream with lasting damage (frames FEC couldn't repair, on average 6 or
  more every 10 minutes over at least a minute of play) steps it down at the
  end of the stream;
* a long clean stream (10 minutes or more, at most one unrepaired frame, no
  drops) steps it back up, towards the Bitrate setting.

Streams shorter than a minute say too little and don't count. Steps are 5 Mbps,
never below 15 Mbps (below that the picture suffers more than a rare drop costs).

Not done: changing the rate during a session. libchiaki has no message that
asks the PS5 for a new rate mid-stream; the PS5 manages its own target inside
the asked rate (and v1.64's auto refresh restores it when it stays low).
"""

from __future__ import annotations

import math

STEP = 5
FLOOR = 15
MIN_PLAYED_S = 60.0  # shorter streams say nothing about the connection
UP_PLAYED_S = 600.0  # clean for this long: try a step higher next time
DOWN_PER_10MIN = 6.0  # unrepaired frames per 10 minutes that count as lasting damage
UP_MAX_UNREPAIRED = 1
HEADROOM = 1.25  # after a drop: the measured rate plus a quarter, rounded up to a step
MEASURE_SAMPLES = 24  # STATS samples (5 s each) looked at for the measured rate: two minutes


def _clamp(v: int, max_mbps: int) -> int:
    lo = min(FLOOR, max_mbps)
    return max(lo, min(int(max_mbps), int(v)))


def start_mbps(max_mbps: int, learned: int) -> int:
    """The rate to ask for at the start: the learned one, never above the setting."""
    return _clamp(learned if learned and learned > 0 else max_mbps, max_mbps)


def after_drop(current: int, max_mbps: int, measured_mbps: float = 0.0, gradual: bool = True) -> int:
    """A network drop mid-stream: one step down for the reconnect, or lower,
    to near the rate the stream measured before the drop (+25%, rounded up to
    a step), never below FLOOR. After a sudden cliff (gradual False) the rate
    stays."""
    if not gradual:
        return _clamp(current, max_mbps)
    new = current - STEP
    if measured_mbps and measured_mbps > 0:
        new = min(new, int(math.ceil(measured_mbps * HEADROOM / STEP - 1e-9)) * STEP)
    return _clamp(new, max_mbps)


GRADUAL_SAMPLES = 4  # STATS samples (5 s each) before a drop that are looked at: 20 s
GRADUAL_LOSSY = 2  # how many of them must have had loss for a drop to count as gradual


def gradual_loss(stats: list[dict]) -> bool:
    """Whether a drop came after loss that built up while pictures still
    came (GRADUAL_LOSSY of the last GRADUAL_SAMPLES samples lost packets or
    frames), rather than a sudden cliff out of a clean stream. `stats` is the
    dropped run's own samples: their lost counters count from its start.
    With fewer than 2 samples that showed pictures it can't tell: True."""
    recent = stats[-(GRADUAL_SAMPLES + 1):]
    if sum(1 for s in recent if s.get("fps", 0) > 0) < 2:
        return True  # too little to tell a cliff: step down as before v1.72
    lossy = 0
    for i, s in enumerate(recent):
        if i == 0 and len(recent) > GRADUAL_SAMPLES:
            continue  # only the baseline for the next sample's counters
        if s.get("fps", 0) <= 0:
            continue
        prev = recent[i - 1] if i > 0 else None
        grew = prev is not None and s.get("net_lost", 0) > prev.get("net_lost", 0)
        if grew or s.get("loss", 0.0) >= 0.01:
            lossy += 1
    return lossy >= GRADUAL_LOSSY


def measured_mbps(stats: list[dict]) -> float:
    """What the stream carried lately: the busiest 5 s of the last two minutes
    of STATS samples that showed pictures (0: nothing measured)."""
    recent = [s.get("mbps", 0.0) for s in stats[-MEASURE_SAMPLES:] if s.get("fps", 0) > 0]
    return max(recent, default=0.0)


def after_stream(current: int, max_mbps: int, played_s: float, unrepaired: int, drops: int) -> tuple[int, str]:
    """The rate for the next stream, and why (empty: unchanged, nothing to log)."""
    current = _clamp(current, max_mbps)
    if played_s < MIN_PLAYED_S:
        return current, ""
    per_10 = unrepaired * 600.0 / played_s
    if drops:
        # Each drop already stepped down when it happened.
        return current, ""
    if per_10 >= DOWN_PER_10MIN:
        new = _clamp(current - STEP, max_mbps)
        if new != current:
            return new, f"{per_10:.1f} unrepaired frames per 10 min at {current} Mbps: {new} Mbps next time"
        return current, ""
    if played_s >= UP_PLAYED_S and unrepaired <= UP_MAX_UNREPAIRED and current < max_mbps:
        new = _clamp(current + STEP, max_mbps)
        return new, f"{played_s / 60:.0f} clean minutes at {current} Mbps: trying {new} Mbps next time"
    return current, ""


def learned_attr(route: str) -> str:
    return "auto_away_mbps" if route == "away" else "auto_home_mbps"
