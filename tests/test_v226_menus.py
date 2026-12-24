"""v2.26, the improved menus: renaming a PS5, going through PSN once, and
the game's name staying on this PC."""
from types import SimpleNamespace

from psrelay.core import diagnostics
from psrelay.core.config import AppConfig, Console
from psrelay.core.runner import StreamSession
from psrelay.ui.app import Api


def _api(monkeypatch):
    cfg = AppConfig(consoles=[Console(name="Living Room PS5", nickname="PS5-1", host="10.0.0.2"), Console(name="Bedroom", nickname="PS5-2", host="10.0.0.3")])
    monkeypatch.setattr(cfg, "save", lambda: None)
    api = Api.__new__(Api)
    api._shell = SimpleNamespace(cfg=cfg)
    return api, cfg


def test_a_ps5_can_be_renamed(monkeypatch):
    api, cfg = _api(monkeypatch)
    assert api.rename_console(0, "  Den   PS5 ")["ok"]
    assert cfg.consoles[0].name == "Den PS5"


def test_a_bad_name_changes_nothing(monkeypatch):
    api, cfg = _api(monkeypatch)
    for index, name in ((0, "  "), (0, "Bedroom"), (7, "Den"), (-1, "Den")):
        assert not api.rename_console(index, name)["ok"], (index, name)
    assert [c.name for c in cfg.consoles] == ["Living Room PS5", "Bedroom"]


def test_through_psn_once_leaves_the_ps5s_own_choice_alone():
    c = Console(name="Living Room PS5", nickname="PS5-1", host="10.0.0.2")
    before = c.route
    assert StreamSession(AppConfig(), c, lambda e: None, via_psn=True).route == "psn"
    assert c.route == before and StreamSession(AppConfig(), c, lambda e: None).route == before


def test_the_diagnostics_report_leaves_the_game_out():
    src = open(diagnostics.__file__, encoding="utf-8").read()
    assert 'if k != "game"' in src
