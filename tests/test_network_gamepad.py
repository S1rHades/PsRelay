from psrelay.core.network import parse_discovery_reply
from psrelay.input.gamepad import PSButtonGesture, StickRepeater, stick_direction


def test_discovery_awake_and_standby():
    on = parse_discovery_reply(b"HTTP/1.1 200 Ok\nhost-id:ABC\nhost-type:PS5\nhost-name:PS5-123\n", "192.168.1.20")
    assert on.awake and on.name == "PS5-123" and on.host == "192.168.1.20"
    rest = parse_discovery_reply(b"HTTP/1.1 620 Server Standby\nhost-name:PS5-123\n", "192.168.1.20")
    assert rest and not rest.awake
    assert parse_discovery_reply(b"garbage", "1.2.3.4") is None


def test_ps_short_vs_long():
    g = PSButtonGesture(600)
    g.press(0.0)
    assert g.poll(0.3) is None
    assert g.release(0.35) == "ps"
    g.press(1.0)
    assert g.poll(1.61) == "ps_long"
    assert g.poll(1.9) is None  # fires once
    assert g.release(2.0) is None  # no extra short press after a long one


def test_stick_and_repeat():
    assert stick_direction(0.1, 0.2) is None
    assert stick_direction(0.9, 0.3) == "right"
    assert stick_direction(-0.2, -0.8) == "up"
    r = StickRepeater(delay=0.4, rate=0.1)
    fired = [r.update("down", t / 100) for t in range(0, 80)]
    assert fired[0] == "down"
    assert sum(1 for f in fired if f) == 1 + 4  # first press, then repeats at 0.4,0.5,0.6,0.7
    assert r.update(None, 1.0) is None


def test_controller_family():
    from psrelay.input.gamepad import controller_family

    assert controller_family("DualSense Wireless Controller") == "ps5"
    assert controller_family("PS4 Controller") == "ps4"
    assert controller_family("Wireless Controller") == "ps4"
    assert controller_family("Xbox Series X Controller") == "xbox"
    assert controller_family("Nintendo Switch Pro Controller") == "switch"
    assert controller_family("8BitDo SN30") == "generic"


def test_discovery_reaches_every_address_on_the_home_network():
    from psrelay.core import network

    t = network.discovery_targets([("192.168.1.23", 24)], sweep=True)
    assert t[0] == "192.168.1.255"  # directed broadcast for this adapter
    assert "192.168.1.1" in t and "192.168.1.254" in t and "192.168.1.23" not in t
    assert len(t) == 1 + 253
    # A huge network isn't swept (only its broadcast is used).
    big = network.discovery_targets([("10.0.0.5", 8)], sweep=True)
    assert big == ["10.255.255.255"]
