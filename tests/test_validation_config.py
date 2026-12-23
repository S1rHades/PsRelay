import json

from psrelay.core.config import AppConfig, StreamSettings
from psrelay.core.validation import parse_host, parse_mtu, parse_pin


def test_host_forgiving_forms():
    assert parse_host(" 192.168.001.020 ") == ("192.168.1.20", None)
    assert parse_host("http://192.168.1.20:9295/") == ("192.168.1.20", None)
    assert parse_host("PS5-123.local") == ("ps5-123.local", None)
    assert parse_host("[fe80::1]")[0] == "fe80::1"


def test_host_rejections_are_human():
    for bad, needle in [("", "Enter"), ("192.168.1", "four numbers"), ("192.168.1.300", "0 to 255"), ("bad host!", "doesn't look")]:
        value, err = parse_host(bad)
        assert value is None and needle in err


def test_pin():
    assert parse_pin("1234 5678") == ("12345678", None)
    assert parse_pin("1234-5678") == ("12345678", None)
    assert parse_pin("１２３４５６７８") == ("12345678", None)  # full-width digits
    assert parse_pin("123")[1] == "The PIN has 8 digits; you entered 3."


def test_mtu():
    assert parse_mtu("1450") == (1450, None)
    assert parse_mtu("auto") == (None, None)
    assert parse_mtu("9000")[0] is None


def test_stream_settings_clamped():
    s = StreamSettings(bitrate_mbps=999, resolution=1600, fps=120, codec="av1", hw_decoder="x", mtu="abc").normalised()
    assert (s.bitrate_mbps, s.resolution, s.fps, s.codec, s.hw_decoder, s.mtu) == (100, 1080, 60, "h265", "auto", None)


def test_bitrate_snaps_to_a_menu_step():
    """v2.25: up to 100 Mbps, wider steps above 50; a rate between steps (a
    hand-edited config, or the Control Center) lands on the nearest one."""
    from psrelay.core.config import BITRATE_STEPS, snap_bitrate

    assert BITRATE_STEPS[0] == 15 and BITRATE_STEPS[-1] == 100 and 50 in BITRATE_STEPS
    assert [snap_bitrate(v) for v in (10, 15, 42, 47.9, 55, 64, 66, 90, 95, 500, "x")] == [15, 15, 40, 50, 50, 60, 70, 80, 100, 100, 40]
    for v in BITRATE_STEPS:
        assert StreamSettings(bitrate_mbps=v).normalised().bitrate_mbps == v


def test_config_roundtrip_and_tolerant_load(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({
        "stream": {"bitrate_mbps": 10, "unknown": 1},
        "consoles": [{"host": " 192.168.1.20 ", "nickname": "PS5-1"}, {"host": "nope!", "nickname": "x"}, "junk"],
        "last_console": 99,
    }))
    cfg = AppConfig.load(p)
    assert cfg.stream.bitrate_mbps == 15
    assert [c.host for c in cfg.consoles] == ["192.168.1.20"]
    assert cfg.consoles[0].name == "PS5-1"
    assert cfg.last_console == 0
    cfg.save(p)
    assert AppConfig.load(p).consoles[0].nickname == "PS5-1"


def test_corrupt_config_falls_back(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{not json")
    assert AppConfig.load(p).stream.bitrate_mbps == 40  # v1.84 default


def test_chiaki_ng_decoder_choices_mean_hardware_for_psrelays_engine(tmp_path):
    p = tmp_path / "c.json"
    for old in ("d3d11va", "cuda", "vulkan", "auto"):
        p.write_text(json.dumps({"config_version": 2, "stream": {"hw_decoder": old, "engine": "chiaki"}}))
        c = AppConfig.load(p)
        assert c.stream.hw_decoder == "auto" and c.stream.engine == "psrelay"
    p.write_text(json.dumps({"config_version": 2, "stream": {"hw_decoder": "none"}}))
    assert AppConfig.load(p).stream.hw_decoder == "none"


def test_damaged_settings_file_is_kept_and_reported(tmp_path):
    from psrelay.core.config import AppConfig
    p = tmp_path / "config.json"
    for bad in ('{"consoles": null}', '{"config_version": "x"}', '{"stream": {"bitrate_mbps": "lots"}}'):
        p.write_text(bad, encoding="utf-8")
        cfg = AppConfig.load(p)  # must not raise
        assert isinstance(cfg.consoles, list)
    p.write_text('{"consoles": [{"name": "PS5", "nickname": "PS5-1", "host": "192.168.1.20"}], "accent":', encoding="utf-8")
    cfg = AppConfig.load(p)
    assert cfg.load_problem and "damaged" in cfg.load_problem
    kept = list(tmp_path.glob("config.bad-*.json"))
    assert kept and "PS5-1" in kept[0].read_text(encoding="utf-8")   # the consoles are still on disk


def test_console_with_an_unusable_address_is_kept_in_a_copy(tmp_path):
    import json
    from psrelay.core.config import AppConfig
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"consoles": [{"name": "A", "nickname": "A", "host": "192.168.1.20"},
                                          {"name": "B", "nickname": "B", "host": "not a host!!"}]}), encoding="utf-8")
    cfg = AppConfig.load(p)
    assert [c.name for c in cfg.consoles] == ["A"] and "1 saved console" in cfg.load_problem
    assert list(tmp_path.glob("config.bad-*.json"))


def test_save_never_writes_the_notice_and_leaves_no_temp_files(tmp_path):
    import json
    from psrelay.core.config import AppConfig
    cfg = AppConfig()
    cfg.load_problem = "x"
    cfg.save(tmp_path / "config.json")
    assert "load_problem" not in json.loads((tmp_path / "config.json").read_text())
    assert not list(tmp_path.glob(".config-*"))


def test_old_1440_setting_becomes_upscale_to_2k(tmp_path):
    import json
    from psrelay.core.config import AppConfig
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"config_version": 2, "stream": {"resolution": 1440, "upscale": "fsr"}}))
    cfg = AppConfig.load(p)
    assert cfg.stream.resolution == 1080 and cfg.stream.upscale_to == "1440"
    # v1.91: a 1440p request saved by v1.47-v1.90 (More streaming options) is
    # 1080p upscaled to 2K too: the PS5 refuses more than 1080p
    p.write_text(json.dumps({"config_version": 5, "stream": {"resolution": 1440, "upscale_to": "screen"}}))
    got = AppConfig.load(p).stream
    assert (got.resolution, got.upscale_to) == (1080, "1440")


def test_an_experiment_edited_in_the_file_survives_a_save_by_the_open_app(tmp_path):
    """3 Dec: exp_launch_rtt_ms set to 2 in config.json while PSRelay was open
    was written back to 0 when a stream started. The file wins for exp_* keys."""
    import json
    from psrelay.core.config import AppConfig
    p = tmp_path / "config.json"
    cfg = AppConfig()
    cfg.save(p)                         # the app's copy: rtt 0
    d = json.loads(p.read_text(encoding="utf-8"))
    d["stream"]["exp_launch_rtt_ms"] = 2  # edited by hand while the app is open
    d["stream"]["fps"] = 30
    p.write_text(json.dumps(d), encoding="utf-8")
    cfg.stream.fps = 60                 # a setting the app does own changes
    cfg.save(p)
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["stream"]["exp_launch_rtt_ms"] == 2 and cfg.stream.exp_launch_rtt_ms == 2
    assert d["stream"]["fps"] == 60     # the app's own settings still win
    d["stream"]["exp_launch_rtt_ms"] = 9999  # out of range: normalised, not trusted
    p.write_text(json.dumps(d), encoding="utf-8")
    cfg.refresh_experiments(p)
    assert cfg.stream.exp_launch_rtt_ms == 0
