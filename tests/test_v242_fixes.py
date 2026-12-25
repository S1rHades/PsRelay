"""v2.42: the bugs the two audits of 25 Dec found."""
import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from psrelay.core import remembered, updater
from psrelay.input import miccheck
from psrelay.ui.app import Api
from tests.test_v241_app import DATA, SHA, Server

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")


def node(src):
    if not shutil.which("node"):
        pytest.skip("no node")
    out = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# ---- what the pages remember survives a restart ------------------------------
@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(remembered, "app_dir", lambda: tmp_path / "PSRelay")
    return tmp_path / "PSRelay"


def test_kept_between_starts(folder):
    assert remembered.load() == {}
    remembered.keep("psr-week", "2026-W52")
    remembered.keep("psr-psn-Été PS5", "1")
    assert remembered.load() == {"psr-week": "2026-W52", "psr-psn-Été PS5": "1"}
    assert [p.name for p in folder.iterdir()] == ["remembered.json"]


def test_a_damaged_file_starts_over(folder):
    folder.mkdir()
    for bad in (b"{", b"[1]", b"\xff\xfe"):
        (folder / "remembered.json").write_bytes(bad)
        assert remembered.load() == {}
    remembered.keep("psr-week", "a")
    assert remembered.load() == {"psr-week": "a"}


def test_a_file_that_is_busy_is_never_replaced(folder, monkeypatch):
    remembered.keep("psr-week", "a")
    with monkeypatch.context() as m:
        m.setattr(Path, "read_bytes", lambda self: (_ for _ in ()).throw(PermissionError()))
        assert remembered.load() is None  # not {}: the page would save over it later
        remembered.keep("psr-tip", "1")
    assert remembered.load() == {"psr-week": "a"}


def test_the_page_fills_its_storage_and_writes_in_order():
    body = APP[APP.index("  let keepIn = null"):APP.index("  const GUIDE = GUIDES(")]
    got = node("""const box = new Map(); global.localStorage = { getItem: (k) => box.get(k) ?? null, setItem: (k, v) => box.set(k, String(v)) };
      const sent = [], api = { remember: async (k, v) => { await new Promise((r) => setTimeout(r, v === "1" ? 30 : 0)); sent.push([k, v]); if (v === "1") throw new Error("busy"); } };
      """ + body + """
      store("psr-tip", 0); recall({ "psr-week": "w" }); store("psr-tip", 1); store("psr-tip", 2);
      setTimeout(() => console.log(JSON.stringify({ sent, week: box.get("psr-week"), tip: box.get("psr-tip") })), 100);""")
    # Nothing is written before the file has been read, so a start can't empty it.
    assert got == {"sent": [["psr-tip", "1"], ["psr-tip", "2"]], "week": "w", "tip": "2"}


def test_every_page_goes_through_store():
    # A second function of the same name in app.js would quietly replace it.
    assert len(re.findall(r"function (?:store|recall)\(", APP)) == 2
    for f in WEB.glob("*.js"):
        n = f.read_text(encoding="utf-8").count("localStorage.setItem(")
        assert n == (2 if f.name == "app.js" else 0), f.name
    assert APP.index("recall(st.remembered)") < APP.index("renderConsoles();\n    if (S.cfg.consoles.length &&")


# ---- the TV's sleep timer goes on through a reconnect ------------------------
def test_only_an_answer_turns_the_sleep_timer_off():
    act = (ROOT / "android/app/src/main/java/com/metallic/chiaki/stream/StreamActivity.kt").read_text(encoding="utf-8")
    ask = act[act.index("private fun askEnd("):act.index("private var resting")]
    assert "StreamMenu.End.KEEP -> { if(sleep) setSleep(0); dialog.dismiss() }" in ask
    assert "asking.setOnCancelListener { setSleep(0) }" in ask  # Back
    # Dismissed is also what a reconnect does to it, when this screen closes.
    dismissed = re.search(r"asking\.setOnDismissListener \{(.*?)\n\t\t\}", ask, re.S).group(1)
    assert "setSleep" not in dismissed


# ---- one microphone check at a time ------------------------------------------
def test_a_double_press_opens_one_mic_check():
    got = node("global.window = {};\n" + (WEB / "tryout.js").read_text(encoding="utf-8") + """
      let checks = 0, pages = 0; const el = { setAttribute() {}, addEventListener() {} };
      const T = window.TRYOUT({ $: () => el, esc: (x) => x, S: {}, toast() {}, closeModal() {}, openModal: () => pages++,
        api: { mic_check: async () => { checks++; await new Promise((r) => setTimeout(r, 20)); return { ok: true, name: "Mic" }; } } });
      (async () => { await Promise.all([T.openMic(), T.openMic(), T.openTest(), T.openPads()]); const first = [checks, pages]; await T.openMic(); console.log(JSON.stringify([first, [checks, pages]])); process.exit(); })();""")
    assert got == [[1, 1], [2, 2]]


def test_no_microphone_is_left_open(monkeypatch):
    is_open = []

    class Slow:
        def __init__(self, on_level):
            pass

        def start(self, wanted=""):
            time.sleep(0.05)
            is_open.append(self)
            return "Mic"

        def stop(self):
            if self in is_open:
                is_open.remove(self)

    monkeypatch.setattr(miccheck, "MicCheck", Slow)
    shell = SimpleNamespace(mic_check=None, mic_lock=threading.Lock(), session=None, cfg=SimpleNamespace(stream=SimpleNamespace(mic_device="")))
    api = Api(shell)
    both = [threading.Thread(target=api.mic_check, args=(True,)) for _ in range(2)]
    for t in both:
        t.start()
    for t in both:
        t.join()
    assert len(is_open) == 1
    api.mic_check(False)
    assert not is_open


# ---- a file bigger than the release says -------------------------------------
@pytest.mark.parametrize("cuts", [(), (19_500,)])
def test_a_file_that_is_too_big_stops_the_update(tmp_path, monkeypatch, cuts):
    s = Server(DATA, cuts=cuts)
    whole = s.open

    def few(*a, **kw):
        assert len(s.starts) < 5, "downloads it over and over"
        return whole(*a, **kw)

    monkeypatch.setattr(updater, "_open", few)
    monkeypatch.setattr(updater.time, "sleep", lambda t: None)
    with pytest.raises(updater.UpdateError, match="bigger than"):
        updater._get("u1", tmp_path / "app.zip", "", len(DATA) - 1000 if not cuts else len(DATA) - 300, SHA, lambda n: None)
    assert not list(tmp_path.iterdir())
