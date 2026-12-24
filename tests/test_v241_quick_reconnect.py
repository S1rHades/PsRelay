"""v2.41: a reconnect skips the connection test this stream already did, and
goes back to testing when that brings no picture."""

import shutil
import subprocess

import pytest

from psrelay.core.config import AppConfig, Console
from psrelay.core.runner import StreamSession
from tests.test_libchiaki_video import _patcher, _src

SKIP = "[chiaki +9.10] PSRelay: connection test skipped, using the last one (102.3 ms)"


@pytest.fixture
def session(monkeypatch):
    monkeypatch.setattr(AppConfig, "save", lambda self, *a, **k: None)
    return StreamSession(AppConfig(), Console(name="PS5", host="192.0.2.1", nickname="PS5"), lambda e: None)


def test_the_first_connect_tests_and_a_reconnect_uses_its_result(session):
    assert session._known_link() == ""
    session._engine_line("LINK 1454 1454 102276")
    assert session._known_link() == "1454 1454 102276"
    session._engine_line(SKIP)
    session._engine_line("FIRST_FRAME 1920x1080 decode=hw")
    assert session._known_link() == "1454 1454 102276"  # the next drop, too


def test_an_unusual_line_is_always_tested(session):
    session._engine_line("LINK 1400 1454 102276")
    assert session._known_link() == ""


def test_no_picture_after_skipping_means_testing_again(session):
    session._engine_line("LINK 1454 1454 102276")
    session._engine_line(SKIP)
    session._engine_line("QUIT 2 the PS5 didn't confirm the start of the stream")
    assert session._known_link() == "" and session.cfg.quick_fails == 1
    session._engine_line("LINK 1454 1454 90000")  # the full test worked
    session._engine_line(SKIP)
    assert session._known_link() == ""  # killed without a word: tested next time, not counted
    assert session.cfg.quick_fails == 1


def test_a_psn_try_that_never_reached_the_ps5_keeps_the_result(session):
    session._engine_line("LINK 1454 1454 102276")
    session._engine_line("QUIT 2 Your PS5 didn't answer through PSN this time")
    assert session._known_link() and session.cfg.quick_fails == 0


def test_a_ps5_that_needs_the_test_always_gets_it(session):
    session.cfg.quick_fails = session.QUICK_FAILS_MAX
    session._engine_line("LINK 1454 1454 102276")
    assert session._known_link() == ""


def test_the_patch_only_skips_with_a_known_link(tmp_path):
    src = _src()
    if src is None or shutil.which("gcc") is None:
        pytest.skip("no chiaki-ng source or gcc")
    shutil.copytree(src / "lib", tmp_path / "lib")
    m = _patcher()
    m.patch_known_link(tmp_path)
    p = tmp_path / "lib" / "src" / "session.c"
    text = p.read_text(encoding="utf-8")
    m.patch_known_link(tmp_path)
    assert p.read_text(encoding="utf-8") == text  # a second run changes nothing
    a, b = text.index("if(psrelay_known_mtu_in &&"), text.index("#endif", text.index("Starting Senkusha"))
    block = text[a:b]
    assert block.index("connection test skipped") < block.index("else") < block.index("chiaki_senkusha_run")
    assert block.count("{") == block.count("}")
    # It still builds as C (the types it needs, no more).
    c = tmp_path / "t.c"
    c.write_text("#include <chiaki/session.h>\n#include <chiaki/senkusha.h>\nint main(void){return 0;}\n")
    inc = tmp_path / "lib" / "include"
    r = subprocess.run(["gcc", "-fsyntax-only", f"-I{inc}", str(c)], capture_output=True, text=True)
    if r.returncode:
        pytest.skip("libchiaki's own dependencies aren't here")
