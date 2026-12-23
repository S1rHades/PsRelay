"""Auto bitrate (v1.69): the rules (core/autobitrate.py), the same on Android
(AutoBitrate.kt, AutoBitrateTest.kt), and how a stream uses them."""

import re
from pathlib import Path

from psrelay.core import autobitrate as ab

ROOT = Path(__file__).resolve().parents[1]


def test_start_uses_the_learned_rate_never_above_the_setting():
    assert ab.start_mbps(40, 0) == 40
    assert ab.start_mbps(40, 30) == 30
    assert ab.start_mbps(25, 35) == 25


def test_a_drop_steps_down_to_the_floor():
    assert ab.after_drop(40, 40) == 35
    assert ab.after_drop(15, 40) == 15


def test_end_of_stream_rules():
    # v1.84: unrepaired frames no longer step down (7 Dec: the line's own loss
    # held the rate at 20 while another app ran 40 on it); a stream without a drop
    # climbs a step per 2 minutes played.
    assert ab.after_stream(40, 40, 600, 60, 0) == (40, "")  # damage, already at the setting
    assert ab.after_stream(20, 40, 600, 60, 0)[0] == 40  # 10 min, damage or not: 5 steps, capped
    assert ab.after_stream(20, 40, 30, 0, 0) == (20, "")  # too short to say
    assert ab.after_stream(20, 40, 600, 50, 1) == (20, "")  # the drop already stepped down
    assert ab.after_stream(20, 40, 90, 0, 0)[0] == 25  # a minute and a half: one step
    assert ab.after_stream(20, 40, 300, 0, 0)[0] == 30  # 5 minutes: two steps
    assert ab.after_stream(40, 40, 900, 0, 0) == (40, "")  # already at the setting
    assert ab.after_stream(20, 25, 900, 0, 0)[0] == 25  # never above the setting


def test_android_uses_the_same_constants():
    kt = (ROOT / "android/app/src/main/java/com/metallic/chiaki/home/AutoBitrate.kt").read_text(encoding="utf-8")
    for name, value in (("STEP", ab.STEP), ("FLOOR", ab.FLOOR), ("MIN_PLAYED_S", ab.MIN_PLAYED_S),
                        ("CLIMB_EVERY_S", ab.CLIMB_EVERY_S),
                        ("HEADROOM", ab.HEADROOM), ("GRADUAL_LOSSY", ab.GRADUAL_LOSSY)):
        m = re.search(rf"const val {name} = ([\d.]+)", kt)
        assert m and float(m.group(1)) == float(value), name


def _session(tmp_path, monkeypatch, **console):
    from psrelay.core import config, runner
    from psrelay.core.config import AppConfig, Console

    monkeypatch.setattr(config, "app_dir", lambda: tmp_path)
    cfg = AppConfig()
    cfg.stream.bitrate_mbps = 40
    c = Console("PS5", "192.168.1.20", "PS5-1", **console)
    cfg.consoles = [c]
    s = runner.StreamSession(cfg, c, lambda e: None)
    monkeypatch.setattr(s, "_save_quietly", lambda: None)
    return s, c


def test_stream_asks_for_the_learned_rate_and_a_drop_steps_down(tmp_path, monkeypatch):
    from psrelay.core.watchdog import State, Status

    s, c = _session(tmp_path, monkeypatch, auto_home_mbps=30)
    assert s._stream().bitrate_mbps == 30
    assert s.report.settings["bitrate_mbps"] == 30
    s._on_watchdog(Status(state=State.STREAMING))
    s._on_watchdog(Status(state=State.RECOVERING, reason="stall"))
    assert s._stream().bitrate_mbps == 25 and c.auto_home_mbps == 25
    # A failed connect attempt (never streamed) isn't a drop.
    s._on_watchdog(Status(state=State.RECOVERING, reason="timeout"))
    assert s._stream().bitrate_mbps == 25


SPIRAL_1417 = [  # 6 Dec 14:17 (v1.70): loss built up while pictures still came
    "STATS fps=30.0 mbps=9.1 loss=0.0000 lost=0 net_lost=0",
    "STATS fps=30.0 mbps=14.3 loss=0.0000 lost=0 net_lost=0",
    "STATS fps=22.6 mbps=13.8 loss=0.0072 lost=6 net_lost=6",
    "STATS fps=17.0 mbps=16.4 loss=0.0052 lost=23 net_lost=23",
    "STATS fps=10.9 mbps=10.0 loss=0.0457 lost=69 net_lost=69",
    "STATS fps=10.9 mbps=9.9 loss=0.1485 lost=114 net_lost=114",
]
CLIFF = [  # 6 Dec 14:19 and 15:12: clean, then the link fell away within a second
    "STATS fps=29.7 mbps=4.7 loss=0.0000 lost=0 net_lost=0",
    "STATS fps=29.9 mbps=12.0 loss=0.0000 lost=0 net_lost=0",
    "STATS fps=30.0 mbps=13.3 loss=0.0000 lost=0 net_lost=0",
    "STATS fps=29.6 mbps=12.0 loss=0.0000 lost=0 net_lost=0",
    "STATS fps=18.2 mbps=6.1 loss=0.7500 lost=9 net_lost=9",  # the cliff's own second
]


def test_gradual_loss_tells_a_spiral_from_a_cliff():
    from psrelay.core.report import parse_stats

    assert ab.gradual_loss([parse_stats(l) for l in SPIRAL_1417])
    assert not ab.gradual_loss([parse_stats(l) for l in CLIFF])
    assert ab.gradual_loss([])  # nothing to tell from: step down as before
    assert ab.after_drop(30, 40, 13.3, gradual=False) == 30


def test_a_drop_after_a_cliff_keeps_the_rate_but_a_spiral_steps_down(tmp_path, monkeypatch):
    # v1.71 on 6 Dec 15:12 and 15:14: two cliffs to ~1 Mbps at any bitrate,
    # and auto bitrate went 30 -> 25 -> 20 for nothing.
    from psrelay.core.watchdog import State, Status

    s, c = _session(tmp_path, monkeypatch, auto_home_mbps=30)
    assert s._stream().bitrate_mbps == 30
    s.report.feed_line("READY decode=hw")
    for line in CLIFF:
        s.report.feed_line(line)
    s._on_watchdog(Status(state=State.STREAMING))
    s._on_watchdog(Status(state=State.RECOVERING, reason="froze"))
    assert s._stream().bitrate_mbps == 30 and c.auto_home_mbps == 30
    # The next run spirals: steps down near what it carried (16.4 x 1.25 -> 25).
    s.report.feed_line("READY decode=hw")
    for line in SPIRAL_1417:
        s.report.feed_line(line)
    s._on_watchdog(Status(state=State.STREAMING))
    s._on_watchdog(Status(state=State.RECOVERING, reason="froze"))
    assert s._stream().bitrate_mbps == 25


def test_auto_off_asks_for_the_setting(tmp_path, monkeypatch):
    s, c = _session(tmp_path, monkeypatch, auto_home_mbps=20)
    s.cfg.stream.bitrate_auto = False
    assert s._stream().bitrate_mbps == 40


def test_control_center_bitrate_restarts_learning(tmp_path, monkeypatch):
    s, c = _session(tmp_path, monkeypatch, auto_home_mbps=20)
    assert s._stream().bitrate_mbps == 20
    s.bitrate_chosen()
    assert c.auto_home_mbps == 0 and s._stream().bitrate_mbps == 40


def test_learned_rates_survive_a_save(tmp_path):
    from psrelay.core.config import AppConfig, Console

    cfg = AppConfig()
    cfg.consoles = [Console("PS5", "192.168.1.20", "PS5-1", auto_home_mbps=25, auto_away_mbps=120)]
    cfg.save(tmp_path / "c.json")
    back = AppConfig.load(tmp_path / "c.json")
    assert back.consoles[0].auto_home_mbps == 25 and back.consoles[0].auto_away_mbps == 0  # out of range: unlearned
    assert back.stream.bitrate_auto is True


def test_sharp_becomes_fsr_once(tmp_path):
    import json

    from psrelay.core.config import AppConfig

    p = tmp_path / "c.json"
    p.write_text(json.dumps({"config_version": 3, "stream": {"upscale": "sharp"}}))
    assert AppConfig.load(p).stream.upscale == "fsr"
    p.write_text(json.dumps({"config_version": 4, "stream": {"upscale": "sharp"}}))
    assert AppConfig.load(p).stream.upscale == "sharp"  # picked again since: kept


def test_v184_moves_to_40_mbps_relearns_and_fits_once(tmp_path):
    # 7 Dec: bitrate 30 (the old default), learned 20 away, Stretch on a
    # 1920x1200 laptop. Another app ran 39-40 Mbps on the same line.
    import json

    from psrelay.core.config import AppConfig

    p = tmp_path / "c.json"
    old = {"config_version": 4, "stream": {"bitrate_mbps": 30, "fit": "stretch", "fps": 30},
           "consoles": [{"name": "PS5", "nickname": "PS5-1", "host": "192.168.1.20", "auto_away_mbps": 20, "auto_home_mbps": 35}]}
    p.write_text(json.dumps(old))
    cfg = AppConfig.load(p)
    assert cfg.stream.bitrate_mbps == 40 and cfg.stream.fit == "fit"
    assert cfg.consoles[0].auto_away_mbps == 0 and cfg.consoles[0].auto_home_mbps == 0
    assert cfg.stream.fps == 30  # the user's own choice: kept
    # A setting picked since (saved as version 5) is kept.
    cfg.stream.bitrate_mbps, cfg.stream.fit = 30, "stretch"
    cfg.consoles[0].auto_away_mbps = 25
    cfg.save(p)
    back = AppConfig.load(p)
    assert back.stream.bitrate_mbps == 30 and back.stream.fit == "stretch" and back.consoles[0].auto_away_mbps == 25
    # A bitrate the user had chosen (not the old default) is kept too.
    p.write_text(json.dumps({**old, "stream": {"bitrate_mbps": 25}}))
    assert AppConfig.load(p).stream.bitrate_mbps == 25
