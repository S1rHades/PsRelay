"""Smart frame recovery, latency settings and Wi-Fi performance mode."""

import json
from pathlib import Path

from psrelay.core import engine, report, wifi
from psrelay.core.config import AppConfig, Console, StreamSettings

HOST = {"nickname": "PS5-1", "regist_key": bytes(16), "rp_key": bytes(range(16)), "target": 1000100}


def lines(s: StreamSettings) -> dict:
    text = engine.connect_config(Console("PS5", "192.168.1.20", "PS5-1"), HOST, s)
    return dict(l.split("=", 1) for l in text.splitlines()[:-1])


def test_engine_gets_recovery_and_latency_settings():
    c = lines(StreamSettings(recovery="strong", present="immediate", boost=False))
    assert (c["recovery"], c["present"], c["boost"], c["hide_broken"]) == ("2", "immediate", "0", "1")
    c = lines(StreamSettings(recovery="off"))
    assert (c["recovery"], c["hide_broken"], c["present"], c["boost"]) == ("0", "0", "smooth", "1")


def test_bad_values_fall_back_to_defaults():
    s = StreamSettings(recovery="max", present="vsync", wifi_mode=1).normalised()
    assert (s.recovery, s.present, s.wifi_mode) == ("smart", "smooth", True)


def test_hide_broken_off_from_older_configs_becomes_recovery_off(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"config_version": 2, "stream": {"hide_broken": False}}))
    assert AppConfig.load(p).stream.recovery == "off"
    p.write_text(json.dumps({"config_version": 2, "stream": {"hide_broken": True}}))
    assert AppConfig.load(p).stream.recovery == "smart"


def test_wifi_band_from_channel():
    assert wifi.band_for_channel(6) == "2.4 GHz"
    assert wifi.band_for_channel(36) == "5 GHz" and wifi.band_for_channel(149) == "5 GHz"
    assert wifi.band_for_channel(0) is None and wifi.band_for_channel(None) is None


def test_wifi_mode_is_harmless_off_windows():
    w = wifi.WifiPerformanceMode().start()
    assert w.adapters == 0 and "not applied" in w.describe()
    w.stop()


def test_24ghz_gets_a_tip():
    import time as _t

    r = report.StreamReport("PS5", settings={"fps": 60})
    r.first_frame = _t.time() - 600
    r.wifi_band = "2.4 GHz"
    r.feed_line("STATS fps=60.0 mbps=20.0 loss=0.0000 lost=0 rtt_ms=5.0 decode=hw res=1920x1080 jitter_ms=1.0 pacing_ms=1.0 fec_fail=0 hidden=0")
    assert any("5 GHz" in t for t in r.summary()["tips"])


def test_fsr_upscaling_and_sharpness_reach_the_engine():
    from psrelay.core.config import StreamSettings
    from psrelay.core import engine
    s = StreamSettings(upscale="fsr", fsr_sharpness=0.45).normalised()
    assert s.upscale == "fsr" and s.fsr_sharpness == 0.5  # nearest offered step
    assert StreamSettings(upscale="fsr2").normalised().upscale == "fsr"  # an unknown value means the default
    assert StreamSettings(fsr_sharpness="x").normalised().fsr_sharpness == 0.2
    assert StreamSettings(fsr_sharpness=9).normalised().fsr_sharpness == 2.0
    d = engine._stream_lines(StreamSettings(upscale="fsr", fsr_sharpness=0.5).normalised())
    assert d["upscale"] == "fsr" and d["fsr_sharpness"] == "0.5"


def test_1440p_and_4k_ask_the_ps5_for_1080p_and_upscale():
    # v1.91: a PS5 streams at most 1080p (it refused 1440p: "AvCap failed");
    # 2K/4K are built on this PC. A chosen Upscale to is kept.
    from psrelay.core.config import StreamSettings
    from psrelay.core import engine
    for res in (1440, 2160):  # 4K upscaling was removed in v1.91: 2K
        d = engine._stream_lines(StreamSettings(resolution=res).normalised())
        assert (d["width"], d["height"], d["upscale_to"]) == (1920, 1080, 1440)
    d = engine._stream_lines(StreamSettings(resolution=720, upscale_to="1440").normalised())
    assert (d["height"], d["upscale_to"]) == (720, 1440)


def test_picture_fit_colour_and_fsr_noise_filter_reach_the_engine():
    from psrelay.core.config import StreamSettings
    from psrelay.core import engine
    d = engine._stream_lines(StreamSettings(fit="stretch", color="vivid", fsr_denoise=False).normalised())
    assert (d["fit"], d["color"], d["fsr_denoise"]) == ("stretch", "vivid", 0)
    s = StreamSettings(fit="zoom", color="neon").normalised()
    assert (s.fit, s.color, s.fsr_denoise) == ("fit", "accurate", True)


def test_hdr_output_reaches_the_engine_auto_by_default():
    from psrelay.core.config import StreamSettings
    from psrelay.core import engine
    assert engine._stream_lines(StreamSettings().normalised())["hdr"] == "auto"
    assert engine._stream_lines(StreamSettings(hdr="off").normalised())["hdr"] == "off"
    assert StreamSettings(hdr="dolby").normalised().hdr == "auto"
    src = (Path(__file__).resolve().parents[1] / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert '!strcmp(k, "hdr")' in src, "the engine reads hdr= from PSRelay"


def test_keep_10bit_on_an_sdr_screen_reaches_the_engine_off_by_default():
    from psrelay.core.config import StreamSettings
    from psrelay.core import engine
    assert engine._stream_lines(StreamSettings().normalised())["hdr_sdr"] == "sdr"
    assert engine._stream_lines(StreamSettings(hdr_sdr="10bit").normalised())["hdr_sdr"] == "10bit"
    assert StreamSettings(hdr_sdr="12bit").normalised().hdr_sdr == "sdr"
    src = (Path(__file__).resolve().parents[1] / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    assert '!strcmp(k, "hdr_sdr")' in src, "the engine reads hdr_sdr= from PSRelay"
    assert "if(!cfg.hdr_keep_10bit)\n\t\t\tcfg.codec = CHIAKI_CODEC_H265;" in src, "Keep 10-bit skips the SDR fallback"
    assert "render_params.deband_params = &deband" in src, "Sharp and FSR deband"


def test_upscale_to_2k_and_4k_reaches_the_engine_and_the_ps5_still_sends_1080p():
    from psrelay.core.config import StreamSettings
    from psrelay.core import engine
    for choice, h in (("screen", 0), ("1440", 1440), ("2160", 1440)):  # v1.91: a saved 4K is 2K
        d = engine._stream_lines(StreamSettings(upscale_to=choice).normalised())
        assert d["upscale_to"] == h and d["height"] == 1080   # the PS5 is still asked for 1080p
    assert StreamSettings(upscale_to="8k").normalised().upscale_to == "screen"


def test_summary_reports_the_size_the_picture_was_built_at():
    from psrelay.core.report import StreamReport
    r = StreamReport("PS5", engine="psrelay", settings={"upscale_to": "2160"})
    r.feed_line("FIRST_FRAME 1920x1080 decode=hw")
    r.feed_line("STATS fps=59 mbps=20 out_h=1440")
    assert r.summary()["upscaled_to"] == 1440
