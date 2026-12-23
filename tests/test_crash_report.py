"""v2.32: when the engine crashes, the log says where (engine/crash.h). The
crash itself is tested in CI: scripts/read_crash.py --selftest (Windows) and
scripts/android_smoketest.sh (Android TV)."""

from psrelay.core import logupload
from psrelay.core.report import StreamReport
from tests.test_watchdog import make, run

LINES = ["CRASH code=0xC0000005 psrelay-engine.exe+0x1a2b3 run_s=812 writing 0x0",
         "CRASH #0 psrelay-engine.exe+0x1a2b3", "CRASH #1 libplacebo-360.dll+0x4c5d6", "CRASH #2 ntdll.dll+0x5aa58"]


def test_the_summary_names_each_crash_and_the_upload_keeps_its_lines():
    r = StreamReport("PS5")
    r.feed_line("READY decode=hw")
    for line in LINES:
        r.feed_line(line + "\n")
    r.feed_line("READY decode=hw")  # reconnected: the crash is still in the summary
    assert r.summary()["crashes"] == ["code=0xC0000005 psrelay-engine.exe+0x1a2b3 run_s=812 writing 0x0"]
    text = "\n".join(LINES)
    assert logupload.anonymize(text) == text


def test_windows_crash_codes_are_readable():
    wd, clock, *_ = make([dict(rate_kbps=lambda t: 30000, exit_at=2, exit_code=0xC0000374)])
    reasons = []
    wd._on_change = lambda st: reasons.append(st.reason)
    wd.start()
    run(wd, clock, 4)
    assert any("(code 0xc0000374)" in r for r in reasons)
