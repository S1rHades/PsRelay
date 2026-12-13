"""v2.8: the mock UI matches the real config, and the old web Control
Center only gets the events it reads (menu review, 13 Dec 2026)."""
import re
from pathlib import Path

from psrelay.core.config import AppConfig
from psrelay.ui import app as ui_app

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"


def _mock_cfg_block() -> str:
    src = (WEB / "bridge.js").read_text(encoding="utf-8")
    start = src.index("const cfg = {")
    return src[start:src.index("\n    };", start)]


def test_mock_config_has_every_real_key():
    block = _mock_cfg_block()
    real = ui_app._config_for_ui(AppConfig())
    missing = [k for k in real if not re.search(rf"\b{k}:", block)]
    for group in ("stream", "watchdog", "controls"):
        line = re.search(rf"\b{group}: \{{(.*?)\}},", block).group(1)
        missing += [f"{group}.{k}" for k in real[group] if not re.search(rf"\b{k}:", line)]
    assert not missing, f"bridge.js mock config lacks {missing}"


def test_mock_sessions_use_real_report_shapes():
    src = (WEB / "bridge.js").read_text(encoding="utf-8")
    assert 'resolution: "1080p"' not in src and 'codec: "hevc"' not in src
    assert "chiaki_bundled:" in src


def test_overlay_gets_only_the_events_it_reads():
    html = (WEB / "overlay.html").read_text(encoding="utf-8")
    read = set(re.findall(r'e\.type === "(\w+)"', html))
    assert read == set(ui_app.OVERLAY_EVENTS)
    src = Path(ui_app.__file__).read_text(encoding="utf-8")
    assert 'if evt.get("type") in OVERLAY_EVENTS:\n            self._push(self.overlay, evt)' in src
