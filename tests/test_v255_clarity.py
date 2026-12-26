"""v2.55: Clarity, compression specks smoothed and soft texture lifted around FSR's sharpening (Windows)."""
import ast
import re
from pathlib import Path

from psrelay.core import engine
from psrelay.core.config import StreamSettings
from psrelay.core.runner import study_settings

ENGINE = (Path(__file__).resolve().parents[1] / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")


def c_string(name):
    body = re.search(rf"static const char {name}\[\] =(.*?);(?: //[^\n]*)?\n(?=static|//)", ENGINE, re.S).group(1)
    return "".join(ast.literal_eval(f'"{p}"') for p in re.findall(r'"((?:[^"\\]|\\.)*)"', body))


def test_off_by_default_and_reaches_the_engine():
    lines = lambda **k: engine._stream_lines(StreamSettings(**k).normalised())["clarity"]
    assert lines() == 0 and lines(clarity=True) == 1
    assert '!strcmp(k, "clarity")' in ENGINE
    assert study_settings(StreamSettings(clarity=True))["clarity"] is True


def test_off_leaves_amds_sharpening_exactly_as_it_was():
    # The engine cuts rcas_body before rcas_end and puts Clarity between them:
    # only right while AMD's text really ends that way.
    assert c_string("rcas_body").endswith(c_string("rcas_end"))
    assert 'clarity ? clarity_glsl : ""' in ENGINE and 'clarity ? clarity_passes : ""' in ENGINE
    # HDR10 output packs edges into smaller steps: outlines would glow.
    assert "bool clarity = cfg.clarity && !hdr_plan.hdr;" in ENGINE


def test_clarity_goes_before_fsr_when_the_chip_is_too_slow():
    branch = ENGINE[ENGINE.index("if(step == STEP_FRAME_GEN_OFF)"):]
    assert branch.index("cfg.clarity = false;") < branch.index("set_upscale(lower_upscale(upscale_level));")
