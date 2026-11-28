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
    s = StreamSettings(bitrate_mbps=999, resolution=1440, fps=120, codec="av1", hw_decoder="x", mtu="abc").normalised()
    assert (s.bitrate_mbps, s.resolution, s.fps, s.codec, s.hw_decoder, s.mtu) == (50, 1080, 60, "h265", "auto", None)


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
    assert AppConfig.load(p).stream.bitrate_mbps == 30


def test_v1_d3d11va_default_migrates_to_auto_but_v2_choice_is_kept(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"stream": {"hw_decoder": "d3d11va"}}))
    assert AppConfig.load(p).stream.hw_decoder == "auto"
    p.write_text(json.dumps({"config_version": 2, "stream": {"hw_decoder": "d3d11va"}}))
    assert AppConfig.load(p).stream.hw_decoder == "d3d11va"
