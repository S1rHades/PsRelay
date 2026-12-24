"""v2.38: more menu motion, a picture beside each setting, and the Night city background."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "psrelay" / "ui" / "web"
MOMENTS, MOTION, PICTURES, APP, NAV, OSK, CSS, HTML, AMBIENT = (
    (WEB / f).read_text(encoding="utf-8")
    for f in ("moments.js", "motion.js", "pictures.js", "app.js", "nav.js", "osk.js", "style.css", "index.html", "ambient.js"))
OFFERED = set(re.findall(r"\w+", MOMENTS[MOMENTS.rindex("Object.assign(MOTION, {"):].split("})")[0])) - {"Object", "assign", "MOTION"}


def test_every_move_is_used_and_every_use_exists():
    calls = APP + NAV + OSK
    assert OFFERED and not {f for f in OFFERED if not re.search(rf"MOTION\.{f}\b", calls)}
    old = set(re.findall(r"\w+", MOTION[MOTION.index("window.MOTION = {"):].split("};")[0]))
    assert set(re.findall(r"MOTION\.(\w+)", calls)) <= OFFERED | old
    assert HTML.index("motion.js") < HTML.index("moments.js") < HTML.index("osk.js")


def test_every_move_stops_with_reduce_motion():
    for name in OFFERED - {"LINK", "older"}:
        body = re.search(rf"function {name}\(.*?(?=\n  (?:function|const|//|let|Object))", MOMENTS, re.S)
        assert body and re.search(r"on\(\)|still\(\)", body.group(0)), name


def test_moves_are_short():
    # The longer ones are named in docs/ux-laws.md, under Motion.
    long = {900, 1300, 1400}
    times = {int(t) for t in re.findall(r"\], (\d+)(?:, \{|\))", MOMENTS)}
    assert len(times) > 10 and {t for t in times if t > 500} <= long


def test_loops_only_show_work_in_progress():
    block = CSS[CSS.index("More menu motion (v2.38"):]
    assert set(re.findall(r"animation: (\w[\w-]*) [^;]*infinite", block)) == {"circling"}


def test_pictures_play_once_and_never_over_a_stream():
    assert '"streaming"' in PICTURES and '"reduce-motion"' in PICTURES
    keys = set(re.findall(r'key: "(\w+)"', APP))
    drawn = {k for k in ("bitrate_mbps", "codec", "resolution", "frame_gen", "present", "mtu") if re.search(rf"\b{k}\b", PICTURES)}
    assert len(drawn) == 6 and drawn <= keys


def test_slow_backgrounds_draw_less():
    assert "speed < 0.5 ? 66 : 33" in AMBIENT
    assert "now - from > 4000" in AMBIENT  # a tile in the picker plays for four seconds


def test_the_version_lights_up_once(tmp_path):
    from psrelay.core.config import AppConfig
    f = tmp_path / "config.json"
    f.write_text('{"seen_version": "2.37"}', encoding="utf-8")
    assert AppConfig.load(f).seen_version == "2.37"
    src = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")
    body = src[src.index("def _new_version"):][:500]
    assert "cfg.seen_version = __version__" in body and "bool(seen)" in body


def test_no_setting_picture_covers_a_small_window():
    """.sp.picture, .sp.sun and .sp.vol come later in the file: the narrow rule must outweigh them."""
    assert "#set-side :is(h3, .sp, .pf) { display: none; }" in (WEB / "style.css").read_text(encoding="utf-8")


def test_a_disk_that_cant_be_written_never_stops_home(monkeypatch):
    from types import SimpleNamespace
    from psrelay.ui import app

    def full():
        raise OSError("read-only")
    cls = next(c for c in vars(app).values() if isinstance(c, type) and hasattr(c, "_new_version"))
    me = SimpleNamespace(_shell=SimpleNamespace(cfg=SimpleNamespace(seen_version="2.37", save=full)))
    assert cls._new_version(me) is True


def test_laptop_review_fixes_stay():
    draw = APP[APP.index("function showDebrief"):APP.index("function isBest")]
    assert "follow(m, sm);\n    };" in draw                      # the graph answers after each redraw
    assert "renderMapping(); MOTION.key(" in APP                 # the ring goes on the new drawing
    assert ".launch:not(.rc) #conn-drain" in CSS                 # no reconnect bar on a first connect
    assert CSS.count("\n.pf-wire {") == 1 and ".pf-cable {" in CSS  # two lines, two names
