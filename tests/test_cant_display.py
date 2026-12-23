"""v2.30: the PS5 saying "this can't be shown over Remote Play" (a cloud game).
On 23 Dec it crashed the engine 12 times in 13 minutes: libchiaki calls the app back
and PSRelay had never set the callback. Checked against the real libchiaki
source when it's there (CHIAKI_SRC or build/chiaki-ng-src), like
test_libchiaki_psn.py."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from psrelay.core import report
from tests.test_libchiaki_video import _patcher, _src

ROOT = Path(__file__).resolve().parents[1]


def _run(lib: Path, out: Path, *args: str) -> subprocess.CompletedProcess:
    exe = out / "cantdisplay"
    subprocess.run(["gcc", "-w", f"-I{lib / 'src'}", f"-I{lib / 'include'}", "-o", str(exe),
                    str(ROOT / "tests" / "cantdisplay_harness.c"), str(lib / "src" / "log.c"),
                    "-Wl,--unresolved-symbols=ignore-all", "-lpthread", "-lm"], check=True)
    return subprocess.run([str(exe), *args], capture_output=True, text=True)


def test_the_message_no_longer_crashes_libchiaki(tmp_path):
    src = _src()
    if src is None or shutil.which("gcc") is None or sys.platform != "linux":
        # Linking ctrl.c without the rest of libchiaki needs a Linux linker; CI's Linux job runs this.
        pytest.skip("no chiaki-ng source or gcc, or not Linux")
    shutil.copytree(src / "lib", tmp_path / "lib")
    ctrl = tmp_path / "lib" / "src" / "ctrl.c"
    m = _patcher()
    if "psrelay_cant_display" not in ctrl.read_text(encoding="utf-8"):
        assert _run(tmp_path / "lib", tmp_path).returncode < 0  # as shipped: a crash
    m.patch_cant_display(tmp_path)
    once = ctrl.read_text(encoding="utf-8")
    m.patch_cant_display(tmp_path)
    assert ctrl.read_text(encoding="utf-8") == once
    alone = _run(tmp_path / "lib", tmp_path)
    assert (alone.returncode, alone.stdout) == (0, "calls=0 last=-1\n")
    heard = _run(tmp_path / "lib", tmp_path, "listen")
    assert heard.stdout == "calls=2 last=0\n"  # blocked, then allowed again


@pytest.mark.parametrize("path", ["engine/psrelay_engine.c", "android/app/src/main/cpp/chiaki-jni.c"])
def test_both_apps_listen_before_the_session_starts(path):
    text = (ROOT / path).read_text(encoding="utf-8")
    assert text.index("chiaki_session_ctrl_set_display_sink(") < text.index("chiaki_session_start(")


def test_the_build_applies_the_patch():
    text = (ROOT / "scripts" / "patch_libchiaki.py").read_text(encoding="utf-8")
    assert "patch_cant_display(" in text[text.index('if __name__ == "__main__":'):]


def _failed(*lines: str) -> report.Ending:
    r = report.StreamReport(console="PS5", engine="psrelay", settings={})
    for line in lines:
        r.feed_line(line)
    r.on_watchdog("failed", "Gave up after 5 reconnects.", 0, 5)
    return r.ending()


def test_a_failed_connection_says_the_ps5_is_blocking():
    assert _failed("READY decode=hw", "BLOCKED 1", "QUIT 2 Unknown").title == "Your PS5 is blocking Remote Play"
    # allowed again, or another run since: not the reason any more
    assert "blocking" not in _failed("READY decode=hw", "BLOCKED 1", "BLOCKED 0", "QUIT 2 Unknown").title
    assert "blocking" not in _failed("READY decode=hw", "BLOCKED 1", "READY decode=hw", "QUIT 2 Unknown").title
