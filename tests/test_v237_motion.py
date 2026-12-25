"""v2.37: menu motion. Short, skipped with Reduce motion and while streaming, and every hook has its function."""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "psrelay" / "ui" / "web"
MOTION, APP, NAV, CSS, HTML = ((WEB / f).read_text(encoding="utf-8") for f in ("motion.js", "app.js", "nav.js", "style.css", "index.html"))
MORE = (WEB / "moments.js").read_text(encoding="utf-8")  # v2.38: tests/test_v238_moments.py checks its own moves


def test_every_hook_exists():
    own = re.sub(r"kit: \{.*?\},", "", MOTION[MOTION.index("window.MOTION = {"):].split("};")[0])  # kit's are MOTION.kit.still and so on
    offered = {x.split(":")[0].strip() for x in own.split("{", 1)[1].split(",")}
    offered |= set(re.findall(r"\w+", MORE[MORE.rindex("Object.assign(MOTION, {"):]))
    used = set(re.findall(r"MOTION\.(\w+)\(", APP + NAV))
    assert used and used <= offered, used - offered
    assert HTML.index("motion.js") < HTML.index("nav.js")


def test_a_setting_symbol_is_slow_enough_to_follow():
    wake = MOTION[MOTION.index("function wake("):MOTION.index("// 4. A settings page")]
    assert "const SLOW = 1600, GENTLE = " in MOTION
    assert wake.count("SLOW, GENTLE)") == 3 and not re.search(r"\], \d+", wake)


def test_nothing_moves_with_reduce_motion_or_while_streaming():
    guard = MOTION[MOTION.index("const on = "):].split("\n")[0]
    for part in ('"reduce-motion"', '"streaming"', "document.hidden"):
        assert part in guard
    still = MOTION[MOTION.index("const still = "):].split("\n")[0]  # the reconnecting picture: no game on screen then
    assert '"reduce-motion"' in still
    for name in ("snap", "reach", "spent"):
        assert "still()" in MOTION[MOTION.index(f"function {name}("):][:200]
    assert MOTION.count("still()") == 3


def test_every_move_is_500_ms_or_less():
    times = [int(t) for t in re.findall(r"\], (\d+)(?:, \{|\))", MOTION)]
    assert len(times) > 20 and max(times) <= 500, max(times)


def test_loops_only_show_work_in_progress():
    block = CSS[CSS.index("Menu motion (v2.37"):CSS.index("More menu motion (v2.38")]
    assert set(re.findall(r"animation: (\w+) [^;]*infinite", block)) == {"ping", "breathe", "swing"}
    secs, n = re.search(r"animation: frames ([\d.]+)s linear (\d+);", block).groups()
    assert float(secs) * int(n) <= 5  # WCAG 2.2.2


def test_closing_never_keeps_the_window():
    app = (WEB.parent / "app.py").read_text(encoding="utf-8")
    body = app[app.index("    def _on_closing(self):"):].split("\n    def ")[0]
    for part in ("self._closing", "reduce_motion", "session.active", "_windows_is_closing()"):
        assert part in body
    # The timer that closes it doesn't wait for the page.
    assert "threading.Timer(0.42, self.quit).start()" in body and "threading.Thread(target=self._push" in body
    assert "self._closing = True" in app[app.index("    def quit(self):\n        self._closing"):][:80]


def test_every_offered_move_is_used():
    offered = set(re.findall(r"(\w+)(?=[,:}\s])", MOTION[MOTION.index("window.MOTION = {"):].split("};")[0])) - {"window", "MOTION", "doze", "on", "el", "null"} - set(re.findall(r"\w+", MOTION[MOTION.index("kit: {"):].split("}")[0]))
    assert not {f for f in offered if f"MOTION.{f}(" not in APP + NAV}


def test_the_background_behind_connecting_never_shows_over_a_stream():
    for rule in re.findall(r"^body\.launching.*$", CSS, re.M):
        assert rule.startswith("body.launching:not(.streaming)"), rule
    assert 'classList.remove("launching")' in APP[APP.index("function closeModal("):][:300]


def test_home_rests_only_when_nothing_else_is_open():
    rest = APP[APP.index("  function rest() {"):][:400]
    assert "NAV.top() !== base" in rest and "S.connecting" in rest and '"streaming"' in rest
    act = NAV[NAV.index("function action(name)"):][:400]
    assert act.index("NAV.woke()") < act.index("act(layer, name)")  # the press that wakes it does nothing else


def test_the_drawing_ps5_is_the_same_ps5():
    lines = lambda f: re.findall(r' d="([^"]+)"', (WEB / f).read_text(encoding="utf-8"))
    assert lines("console-draw.svg") == lines("console.svg")


def test_a_click_or_tap_that_wakes_home_does_nothing_else():
    click = NAV[NAV.index('addEventListener("pointerdown"'):][:400]
    assert click.index("NAV.woke()") < click.index("if (waking) ev.stopImmediatePropagation()")
    assert 'MOTION.press(); // one still being drawn' in APP
