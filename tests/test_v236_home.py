"""v2.36: home is your PS5 and Connect; the game list and all it did are gone."""
import re
from pathlib import Path
from types import SimpleNamespace

from psrelay.core import network

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "psrelay" / "ui" / "web"
KT = ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "metallic" / "chiaki"


def _read(p):
    return p.read_text(encoding="utf-8")


def test_the_page_and_both_apps_agree_on_connects_arguments():
    # Android reads them by position, so a dropped one would shift the rest.
    assert "api.connect(index, attempt, conn.via)" in _read(WEB / "app.js")
    assert "def connect(self, index, attempt=0, via=\"\"):" in _read(ROOT / "psrelay" / "ui" / "app.py")
    assert 'connect(args.optInt(0, -1), args.optString(2) == "psn")' in _read(KT / "home" / "PsrApi.kt")


def test_psrelay_no_longer_reads_trophies_or_presses_buttons():
    src = [*(ROOT / "psrelay").rglob("*.py"), *KT.rglob("*.kt"), *WEB.glob("*.js"), *(ROOT / "engine").glob("*.[ch]")]
    for p in src:
        assert not re.search(r"trophyTitles|api\.games|LaunchAssist|assistPress|inject_now", _read(p)), p


def test_what_the_list_saved_is_deleted():
    assert 'shutil.rmtree(app_dir() / "library", ignore_errors=True)' in _read(ROOT / "psrelay" / "ui" / "app.py")
    assert 'File(filesDir, "library").deleteRecursively()' in _read(KT / "home" / "HomeActivity.kt")


def test_discovery_says_on_or_resting():
    on = network.parse_discovery_reply(b"HTTP/1.1 200 Ok\nhost-type:PS5\nhost-name:PS5-123\n", "192.168.1.20")
    rest = network.parse_discovery_reply(b"HTTP/1.1 620 Server Standby\nhost-name:PS5-123\n", "192.168.1.20")
    assert on.awake and not rest.awake and rest.name == "PS5-123"


def test_a_battery_level_only_comes_with_bluetooth():
    from psrelay.input.gamepad import Gamepad

    def read(guid, level):
        js = SimpleNamespace(get_power_level=lambda: level, get_name=lambda: "DualSense Wireless Controller", get_guid=lambda: guid)
        gp = Gamepad(lambda a: None)
        Gamepad._read_battery(gp, {0: SimpleNamespace(as_joystick=lambda: js, get_mapping=dict)})
        return gp.battery

    assert read("050057564c050000e60c000000006800", "medium")["pct"] == 55
    assert read("030057564c050000e60c000000006800", "medium") == {"connected": True, "pct": None, "name": "DualSense Wireless Controller", "family": "ps5"}
    assert read("050057564c050000e60c000000006800", "unknown")["pct"] is None


def test_the_lights_are_on_once_a_ps5_is_set_up():
    js, html = _read(WEB / "app.js"), _read(WEB / "index.html")
    assert "2f7bff" in _read(WEB / "console.svg") and "2f7bff" not in _read(WEB / "console-off.svg")
    assert '<img src="console.svg" alt="" class="hero-pic">' in html
    assert "${wayPic()}${GUIDE.three()}" in js.split("function renderWelcome")[1].split("function ")[0]  # v2.38: the way to it, unlit too
    assert 'ps5 = picOf(c, !cut && !lit)' in js
    assert "art(paired.has(f.host), !f.awake)" in js  # v2.49: orange while it rests, as on the console


def test_the_lights_rise_with_each_connecting_step():
    js, css = _read(WEB / "app.js"), _read(WEB / "style.css")
    assert '$("#conn-pic").dataset.step = conn.step;' in js.split("function paintStep()")[1].split("\n  }")[0]
    ups = [int(css.split(f'[data-step="{n}"] .lights {{ --up: ')[1].split("%")[0]) for n in (2, 3, 4, 5)]
    assert ups == sorted(ups) and ups[-1] == 100
    # A dropped or failed connection shows the broken way instead.
    assert ".rc .rise, .fail .rise { display: none; }" in css


def test_controller_settings_light_their_part():
    js, fig = _read(WEB / "app.js"), _read(WEB / "padfig.js")
    assert '["mic", "dualsense", "motion"].includes(row.key)' in js
    for part in ("mic", "dualsense", "motion"):
        assert f"    {part}: \"M" in fig


def test_every_setting_has_a_symbol():
    import re
    js, sym = _read(WEB / "app.js"), _read(WEB / "symbols.js")
    keys = set()
    for name in ("PIC_ROWS", "SMOOTH_ROWS", "CTRL_ROWS", "SYS_ROWS", "ENG_ROWS"):
        keys |= set(re.findall(r'key: "([a-z_]+)"', js.split(f"const {name} = [")[1].split("\n  ];")[0]))
    assert len(keys) > 40
    missing = [k for k in keys if f"    {k}: [" not in sym]
    assert not missing, missing
