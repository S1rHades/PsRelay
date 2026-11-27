from psrelay.core.hwcheck import GPU, Latency, Link, Report, gpu_hevc_support, parse_netsh_wlan, recommend


def test_gpu_hevc_by_generation():
    yes = ["NVIDIA GeForce RTX 3060", "NVIDIA GeForce GTX 1050 Ti", "NVIDIA GeForce GTX 960", "AMD Radeon RX 580",
           "AMD Radeon RX 6700 XT", "Intel(R) UHD Graphics 620", "Intel(R) Iris(R) Xe Graphics", "Intel(R) Arc(TM) A770",
           "AMD Radeon(TM) Graphics", "Intel(R) HD Graphics 530"]
    no = ["NVIDIA GeForce GTX 750 Ti", "NVIDIA GeForce GTX 970", "Intel(R) HD Graphics 4000", "Microsoft Basic Display Adapter"]
    assert all(gpu_hevc_support(n) is True for n in yes), [n for n in yes if gpu_hevc_support(n) is not True]
    assert all(gpu_hevc_support(n) is False for n in no), [n for n in no if gpu_hevc_support(n) is not False]
    assert gpu_hevc_support("Some Unknown Adapter") is None


NETSH = """
There is 1 interface on the system:

    Name                   : Wi-Fi
    Description            : Intel(R) Wi-Fi 6 AX201 160MHz
    State                  : connected
    Radio type             : 802.11ax
    Band                   : 5 GHz
    Channel                : 44
    Receive rate (Mbps)    : 866.7
    Transmit rate (Mbps)   : 866.7
    Signal                 : 88%
"""


def test_netsh_parse():
    d = parse_netsh_wlan(NETSH)
    assert d == {"name": "Wi-Fi", "band": "5 GHz", "signal_pct": 88, "rx_mbps": 866}
    older = parse_netsh_wlan("Name : WLAN\nChannel : 6\nSignal : 40%\n")
    assert older["band"] == "2.4 GHz" and older["rx_mbps"] is None


def rep(**kw):
    r = Report(gpus=[GPU("NVIDIA GeForce RTX 3060", True)], cpu_cores=8, link=Link(kind="ethernet", speed_mbps=1000), latency=Latency(2.0, 1.0, 0.0))
    for k, v in kw.items():
        setattr(r, k, v)
    return r


def test_gigabit_wired_gets_high_bitrate_hevc():
    rec = recommend(rep())
    s = rec.settings
    assert (s.resolution, s.fps, s.codec, s.bitrate_mbps, s.mtu) == (1080, 60, "h265", 40, None)
    assert not rec.warnings


def test_24ghz_wifi_drops_to_720p_15mbps_with_advice():
    rec = recommend(rep(link=Link(kind="wifi", band="2.4 GHz", signal_pct=60, rx_mbps=144)))
    assert (rec.settings.resolution, rec.settings.bitrate_mbps) == (720, 15)
    assert any("5 GHz" in w for w in rec.warnings)


def test_strong_5ghz_and_weak_5ghz():
    assert recommend(rep(link=Link(kind="wifi", band="5 GHz", signal_pct=88, rx_mbps=866))).settings.bitrate_mbps == 30
    assert recommend(rep(link=Link(kind="wifi", band="5 GHz", signal_pct=45, rx_mbps=200))).settings.bitrate_mbps == 20


def test_old_gpu_gets_h264_and_loss_lowers_bitrate():
    rec = recommend(rep(gpus=[GPU("NVIDIA GeForce GTX 750 Ti", False)], latency=Latency(3, 2, 5.0)))
    assert rec.settings.codec == "h264"
    assert rec.settings.bitrate_mbps == 30
    assert "lost" in rec.reasons["bitrate"]


def test_vpn_sets_mtu_and_warns():
    rec = recommend(rep(link=Link(kind="vpn", name="NordLynx")))
    assert rec.settings.mtu == 1400 and rec.settings.bitrate_mbps == 15 and rec.warnings


def test_unreachable_console_warns_but_still_recommends():
    rec = recommend(rep(latency=Latency(None, None, 100.0)))
    assert any("didn't answer" in w for w in rec.warnings)
    assert rec.settings.bitrate_mbps == 40
