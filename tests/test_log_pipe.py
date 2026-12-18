"""v2.22: the engine's output is read even while on_line is stuck.

on_line reaches the UI (the WebView's evaluate_js waits for the page). It used
to run on the thread that reads the engine's pipe, so a slow page left the pipe
unread; once it filled, every engine thread that logs stopped at its next line
and the stream froze. Now the pump only reads, and on_line has its own thread.
"""

import subprocess
import sys
import threading
import time

from psrelay.core.runner import ChiakiProcess, kill_tree

# Writes far more than a pipe holds (64 KB), then says DONE and exits.
CHATTY = (
    "import sys\n"
    "for i in range(4000): print(f'STATS n={i} ' + 'x' * 60, flush=True)\n"
    "print('DONE', flush=True)\n"
)


def start(tmp_path, code, on_line):
    return ChiakiProcess([sys.executable, "-c", code], tmp_path / "log.txt", False, lambda: 0, on_line=on_line)


def test_engine_keeps_writing_while_on_line_is_stuck(tmp_path):
    gate = threading.Event()
    got = []

    def on_line(line):
        gate.wait(20)  # the page doesn't answer
        got.append(line.strip())

    p = start(tmp_path, CHATTY, on_line)
    # The engine writes all 4000 lines and exits although on_line is stuck
    # on the first one (before, it blocked after ~1000 lines).
    p.proc.wait(timeout=15)
    deadline = time.monotonic() + 5
    while "DONE" not in (tmp_path / "log.txt").read_text() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert "DONE" in (tmp_path / "log.txt").read_text()
    assert len(got) <= 1
    gate.set()
    assert p.wait_drained(10)
    # Every line, in order, still reaches on_line.
    assert got[-1] == "DONE" and len(got) == 4001
    assert [int(g.split()[1][2:]) for g in got[:-1]] == list(range(4000))


def test_poll_reports_the_exit_after_the_last_lines(tmp_path):
    got = []

    def on_line(line):
        time.sleep(0.002)
        got.append(line.strip())

    p = start(tmp_path, "print('STATS a=1', flush=True)\nprint('QUIT 2 picture froze', flush=True)\n", on_line)
    while p.poll() is None:
        time.sleep(0.01)
    # The watchdog acts on the exit with the engine's reason already known.
    assert got == ["STATS a=1", "QUIT 2 picture froze"]


def test_graceful_quit_hands_over_the_end_line_first(tmp_path):
    got = []
    code = (
        "import sys, time\n"
        "print('READY', flush=True)\n"
        "for line in sys.stdin:\n"
        "    if line.startswith('QUIT'):\n"
        "        print('END by=\"app\" code=0', flush=True); break\n"
    )
    p = ChiakiProcess([sys.executable, "-c", code], tmp_path / "log.txt", False, lambda: 0,
                      stdin_text="", on_line=lambda l: (time.sleep(0.05), got.append(l.strip())))
    time.sleep(0.5)
    kill_tree(p)
    assert p.proc.poll() is not None
    assert got[-1].startswith("END ")


def test_without_on_line_nothing_waits(tmp_path):
    p = ChiakiProcess([sys.executable, "-c", "print('hi')"], tmp_path / "log.txt", False, lambda: 0)
    p.proc.wait(timeout=10)
    assert p.wait_drained(0)
    assert p.poll() == 0
    assert isinstance(p.proc, subprocess.Popen)
