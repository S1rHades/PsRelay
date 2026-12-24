"""v2.18: Button mapping redone around a drawing of the pad."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
FIG = (WEB / "padfig.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
PY = (ROOT / "psrelay" / "ui" / "app.py").read_text(encoding="utf-8")


def test_page_wiring():
    assert '<script src="padfig.js"></script>' in HTML
    assert HTML.index("padfig.js") < HTML.index("app.js")
    assert 'case "remap_found":' in APP and "api.find_button()" in APP and "api.assign_button(" in APP
    assert '"find_button": ()' in PY and '"assign_button": ("button", "sends")' in PY
    assert "start_remap" not in APP + PY  # one listen-then-pick flow, not two


def test_every_remappable_button_is_on_the_drawing():
    from psrelay.core import controls
    for k in controls.REMAPPABLE + ["ps"]:
        for pad in ("PT_DS", "PT5"):  # DualSense; DualShock 4
            assert f'{k}: [' in FIG.split(f"const {pad} =")[1].split("};")[0], (pad, k)


def test_own_drawing_no_logo():
    # Our own line drawing: no PlayStation logo, no embedded images.
    assert "<image" not in FIG and "data:image" not in FIG and "PlayStation" not in FIG


def test_listening_offers_no_prompts_and_ps_says_why():
    gp = (ROOT / "psrelay" / "input" / "gamepad.py").read_text(encoding="utf-8")
    assert "self.capture is not None and ev.type not in (pygame.CONTROLLERDEVICEADDED, pygame.CONTROLLERDEVICEREMOVED)" in gp  # a pad can sleep while listening (ponytail)
    assert "MAP.listening = true;  // still listening" in APP
    assert "if (MAP.listening) return [];" in APP
    assert "PS stays as it is, so it always reaches the console" in APP
