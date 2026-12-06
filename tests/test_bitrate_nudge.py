"""v1.71 experiment (off by default): Takion's DEBUG/BITRATE message, tried
when the PS5's target stays low on a clean network (engine nudge_decide()).

nothing documents what the PS5 does with it, so these tests pin only what
PSRelay controls: when it is sent, in what order the forms are tried, that a
form that raised the target is the only one sent afterwards, that loss told
to the PS5 spoils a verdict, and that the toggle is undone.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CC = next((c for c in ("gcc", "cc", "clang") if shutil.which(c)), None)
pytestmark = pytest.mark.skipif(not CC, reason="needs a C compiler")

# A scripted run: one line per second, "target asked reported", printed back
# as JSON events (what was sent, what was judged).
HARNESS = r"""
#include <stdio.h>
#include <stdbool.h>
#include <stdlib.h>
%s
int main(void)
{
	Nudge n; nudge_init(&n);
	int target, asked; long reported; double t = 0;
	printf("[");
	bool first = true;
	while(scanf("%%d %%d %%ld", &target, &asked, &reported) == 3)
	{
		NudgeAct a = nudge_decide(&n, t, target, asked, reported);
		if(a.judged >= 0)
			printf("%%s{\"t\":%%.0f,\"judged\":%%d,\"rise\":%%d,\"lossy\":%%d,\"before\":%%d,\"after\":%%d}", first ? "" : ",", t / 1000, a.judged, a.judged_rise, a.judged_lossy, a.judged_before, a.judged_after), first = false;
		if(a.send)
			printf("%%s{\"t\":%%.0f,\"send\":%%d,\"toggle\":%%d,\"has_change\":%%d,\"change\":%%g}", first ? "" : ",", t / 1000, a.form, a.toggle, a.has_change, (double)a.change), first = false;
		t += 1000;
	}
	printf("]\n");
	return 0;
}
"""


@pytest.fixture(scope="module")
def nudge(tmp_path_factory):
    engine = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    m = re.search(r"// NUDGE_DECIDE_BEGIN.*?// NUDGE_DECIDE_END", engine, re.S)
    assert m, "NUDGE_DECIDE markers missing from engine/psrelay_engine.c"
    d = tmp_path_factory.mktemp("nudge")
    (d / "n.c").write_text(HARNESS % m.group(0), encoding="utf-8")
    subprocess.run([CC, "-std=c11", "-Wall", "-Werror", "-Wno-unused-const-variable", "-o", str(d / "n"), str(d / "n.c")], check=True)

    def run(lines):
        text = "".join(f"{t} {a} {r}\n" for t, a, r in lines)
        return json.loads(subprocess.run([str(d / "n")], input=text, capture_output=True, text=True, check=True).stdout)
    return run


def low(seconds, target=12000, asked=40000, reported=0):
    return [(target, asked, reported)] * seconds


def test_never_sent_at_the_asked_rate_or_while_loss_is_told(nudge):
    assert nudge(low(300, target=38000)) == []
    # Low, but loss told every 20 s: never 30 s clean.
    lines = []
    for i in range(300):
        lines.append((12000, 40000, i // 20))
    assert nudge(lines) == []


def test_waits_for_30_clean_seconds_then_tries_each_form_20_s_apart(nudge):
    ev = nudge(low(400))
    sends = [e for e in ev if "send" in e]
    assert [e["send"] for e in sends] == list(range(8))
    assert sends[0]["t"] == 30
    assert all(b["t"] - a["t"] >= 20 for a, b in zip(sends, sends[1:]))
    # every form judged "no change" (the target never moved)
    assert [e["judged"] for e in ev if "judged" in e] == list(range(8))
    assert not any(e["rise"] for e in ev if "judged" in e)


def test_the_forms_and_their_values(nudge):
    sends = [e for e in nudge(low(400, target=12000, asked=40000)) if "send" in e]
    vals = [(e["toggle"], e["has_change"], e["change"]) for e in sends]
    assert vals == [(0, 1, 0.25), (0, 1, 1.25), (0, 1, 28.0), (0, 1, 28000.0), (0, 1, 40000.0), (0, 1, 4e7),
                    (1, 0, 0.0), (1, 0, 0.0)]  # the second toggle undoes the first


def test_a_form_that_raised_the_target_is_the_only_one_sent_afterwards(nudge):
    # Form 0 at 30 s, form 1 at 51 s; the target rises after form 1.
    lines = low(60) + low(30, target=20000) + low(240, target=13000)
    ev = nudge(lines)
    judged = [e for e in ev if "judged" in e]
    assert judged[1]["judged"] == 1 and judged[1]["rise"] == 1
    later = [e["send"] for e in ev if "send" in e][2:]
    assert later and set(later) == {1}
    times = [e["t"] for e in ev if "send" in e][2:]
    assert all(b - a >= 60 for a, b in zip(times, times[1:]))


def test_loss_told_meanwhile_gives_no_verdict(nudge):
    lines = low(40) + [(20000, 40000, 1)] + low(100, target=20000, reported=1)
    ev = nudge(lines)
    j = [e for e in ev if "judged" in e][0]
    assert j["judged"] == 0 and j["lossy"] == 1 and j["rise"] == 0


def test_a_toggle_that_worked_is_not_repeated(nudge):
    # Forms 0-5 do nothing; the first toggle (form 6) raises the target.
    lines = low(170)
    ev = nudge(lines)
    t6 = [e["t"] for e in ev if e.get("send") == 6][0]
    lines = low(t6 + 5) + low(400, target=30000) + low(400, target=12000)
    ev = nudge(lines)
    assert [e for e in ev if "judged" in e and e["judged"] == 6][0]["rise"] == 1
    assert [e["send"] for e in ev if "send" in e] == list(range(7))


def test_off_unless_the_setting_is_on():
    engine = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert "if(cfg.exp_bitrate_nudge && session_running)\n\t\t\t\tbitrate_nudge_tick(tgt);" in engine
    from psrelay.core.config import StreamSettings
    assert StreamSettings().normalised().exp_bitrate_nudge is False
