"""v2.40: what a stream's summary and "Your streams" add up to (ideas H1 to H10)."""
from psrelay.core.report import cause, compared

FINE = {"played_s": 1800, "loss_avg_pct": 0.1, "unrepaired_per_min": 0, "reconnects": 0, "route": "home", "frames_lost": 30, "console": "A"}


def test_a_good_stream_blames_nothing():
    assert cause(FINE) is None
    assert cause({**FINE, "wifi_band": "2.4 GHz"}) is None
    assert cause({"played_s": 0, "reconnects": 3}) is None


def test_the_cause_needs_evidence_for_that_part():
    rough = {**FINE, "loss_avg_pct": 2.0}
    assert cause(rough) is None  # at home, nothing says which side
    assert cause({**rough, "network": {"kind": "wifi"}})["part"] == "wifi"
    assert cause({**rough, "network": {"kind": "wired"}})["part"] == "home"
    assert cause({**rough, "route": "away"})["part"] == "internet"
    assert cause({**rough, "route": "away", "wifi_band": "2.4 GHz"})["part"] == "wifi"
    assert cause({**FINE, "local_dropped": 90, "net_lost": 5})["part"] == "device"
    assert cause({**FINE, "decode": "sw"})["part"] == "device"
    assert cause({**FINE, "loss_avg_pct": None, "unrepaired_per_min": None}) is None


def _s(bitrate, lost, **kw):
    return {**FINE, "settings": {"bitrate_mbps": bitrate, "codec": "h265"}, "frames_lost": lost, **kw}


def test_a_changed_setting_is_followed_up_once():
    out = compared(_s(20, 30), [_s(40, 180)])
    assert out == {"changed": [["bitrate_mbps", 40, 20]], "lost": [6.0, 1.0], "verdict": "better"}
    assert compared(_s(40, 180), [_s(20, 30)])["verdict"] == "worse"
    assert compared(_s(20, 30), [_s(40, 32)])["verdict"] == "same"
    assert compared(_s(20, 30), [_s(40, 32, reconnects=2)])["verdict"] == "better"


def test_streams_that_cant_be_compared_say_nothing():
    now = _s(20, 30)
    assert compared(now, []) is None
    assert compared(now, [_s(20, 180)]) is None  # nothing changed
    assert compared(now, [_s(40, 180, route="away")]) is None
    assert compared(now, [_s(40, 180, console="B")]) is None
    assert compared(now, [_s(40, 180, played_s=100)]) is None
    assert compared(now, [_s(40, 180, frames_lost=None)]) is None
    many = _s(40, 180); many["settings"] = {"bitrate_mbps": 40, "codec": "h264", "fps": 30}
    now["settings"]["fps"] = 60
    assert compared(now, [many]) is None  # three changes: nobody knows which one did it
