"""v2.43: the Overlay page lost choices (tests/ui/screens.js presses them), and Windows' check of a new version's files."""
import subprocess
import sys
from pathlib import Path

import pytest

from psrelay.core import updater

WEB = Path(__file__).resolve().parents[1] / "psrelay" / "ui" / "web"


def test_the_mock_answers_with_copies():
    # As the real app does: sharing one object hid the bug from the screen test.
    js = (WEB / "bridge.js").read_text(encoding="utf-8")
    assert "resolve(copies(mock()))" in js and "structuredClone(await f(" in js


def test_a_new_version_runs_once_before_the_swap(tmp_path, monkeypatch):
    ran = []
    monkeypatch.setattr(updater, "install_dir", lambda: tmp_path / "PSRelay")
    monkeypatch.setattr(updater, "can_write", lambda p: True)
    monkeypatch.setattr(updater.sys, "platform", "win32")
    monkeypatch.setattr(updater.subprocess, "run", lambda cmd, **k: ran.append((cmd, k)) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(updater.subprocess, "Popen", lambda cmd, **k: ran.append((cmd, k)))
    updater.apply(tmp_path / "staging", tmp_path)
    (first, k), (swap, _) = ran
    assert first == [str(tmp_path / "staging" / "PSRelay.exe"), "--self-test"]
    assert k["cwd"] == str(tmp_path) and k["timeout"] == updater.FIRST_RUN_S  # not in the folder that moves
    assert swap[0] == "powershell.exe"


def test_a_first_run_that_fails_never_stops_the_update(tmp_path, monkeypatch):
    for err in (OSError("blocked"), subprocess.TimeoutExpired("PSRelay.exe", 60)):
        monkeypatch.setattr(updater.subprocess, "run", lambda *a, _e=err, **k: (_ for _ in ()).throw(_e))
        updater.first_run(tmp_path, tmp_path)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell")
def test_a_busy_log_never_stops_the_swap(tmp_path):
    # The script stops at any error, so a log that something else holds must not be one (v2.46).
    s = updater.build_swap_script(1, tmp_path / "PSRelay", tmp_path / "new", tmp_path / "update.log")
    head = s[:s.index("try {\n  Log ")]  # its settings and Log itself, before it touches anything
    ps = tmp_path / "t.ps1"
    ps.write_text(head + """
$held = [IO.File]::Open($log, 'OpenOrCreate', 'ReadWrite', 'None')
Log 'busy'
$held.Close()
Log 'free'
""", encoding="utf-8-sig")
    out = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps)], capture_output=True, text=True, timeout=60)
    log = (tmp_path / "update.log").read_text()
    assert out.returncode == 0 and "free" in log and "busy" not in log, out.stderr
