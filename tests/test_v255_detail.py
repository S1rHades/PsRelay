"""v2.55: Detail boost, soft texture lifted in the FSR sharpening pass (Windows)."""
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
    lines = lambda **k: engine._stream_lines(StreamSettings(**k).normalised())["detail"]
    assert lines() == "off"
    assert [lines(detail=v) for v in ("light", "strong", "max")] == ["light", "strong", "off"]
    assert '!strcmp(k, "detail")' in ENGINE
    assert study_settings(StreamSettings(detail="light"))["detail"] == "light"


def test_off_leaves_amds_sharpening_exactly_as_it_was():
    # The engine cuts rcas_body before rcas_end and puts the boost between them:
    # only right while AMD's text really ends that way.
    assert c_string("rcas_body").endswith(c_string("rcas_end"))
    assert 'detail > 0 ? detail_glsl : ""' in ENGINE
    # HDR10 output packs edges into smaller steps: outlines would glow.
    assert "float detail = hdr_plan.hdr ? 0 : cfg.detail;" in ENGINE
