from psrelay.core import chiaki, controls


def test_combo_values_use_chiaki_ng_numbering():
    # value N == chiaki-ng button bit 1 << (N-1): Cross bit0 -> 1, L1 bit8 -> 9, PS bit15 -> 16
    assert controls.BUTTONS["cross"] == 1 and controls.BUTTONS["l1"] == 9 and controls.BUTTONS["ps"] == 16
    # chiaki-ng's own defaults: dpad touch 9,10,7,0 and stream menu 9,10,11,12
    assert controls.combo_values(controls.TOUCHPAD_COMBOS["l1_r1_up"]) == [9, 10, 7, 0]
    assert controls.combo_values(controls.MENU_COMBOS["l1_r1_l3_r3"]) == [9, 10, 11, 12]


def test_settings_written_for_chiaki_ng():
    store = chiaki.MemoryStore()
    controls.apply(store, controls.ControlsSettings(touchpad_combo="share_up", touchpad_speed=45, chiaki_menu_enabled=False))
    d = store.data
    assert d["settings/dpad_touch_enabled"] == "true"
    assert [d[f"settings/dpad_touch_shortcut{i}"] for i in range(1, 5)] == [14, 7, 0, 0]
    assert d["settings/dpad_touch_increment"] == 45
    assert d["settings/stream_menu_enabled"] == "false"


def test_normalised_rejects_unknowns():
    c = controls.ControlsSettings(touchpad_combo="x", touchpad_speed=999, control_center="y").normalised()
    assert (c.touchpad_combo, c.touchpad_speed, c.control_center) == ("l1_r1_up", 80, "ps_hold")


def test_vidpid_from_sdl_guid():
    # DualSense over USB: vendor 054c, product 0ce6 (SDL2 GUID layout: bus, crc, vendor, 0, product, 0, version, ...)
    guid = "0300" "0000" "4c05" "0000" "e60c" "0000" "1100" "0000"
    assert controls.vidpid_from_guid(guid) == "0x054c:0x0ce6"
    assert controls.vidpid_from_guid("zz") is None


def test_mapping_parse_build_and_remap_swaps():
    sdl = "030000004c050000e60c000000000000,PS5 Controller,a:b0,b:b1,x:b2,y:b3,leftshoulder:b4,platform:Windows"
    name, pairs = controls.parse_mapping(sdl)
    assert name == "PS5 Controller" and pairs["a"] == "b0"
    new = controls.remap(pairs, "cross", "b1")  # Cross now on the button Circle used
    assert new["a"] == "b1" and new["b"] == "b0"  # Circle gets Cross's old button: no duplicates
    assert new["platform"] == "Windows"
    s = controls.build_mapping(name, new)
    assert s.startswith("PS5 Controller,") and ",a:b1," in s and s.count(",") == len(new)
    assert controls.parse_mapping(s) == (name, new)  # chiaki-ng's stored form round-trips
