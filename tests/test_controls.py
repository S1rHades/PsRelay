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


DS = {"a": "b0", "b": "b1", "x": "b2", "y": "b3", "leftshoulder": "b9", "rightshoulder": "b10", "guide": "b5",
      "dpup": "b11", "lefttrigger": "a4", "platform": "Windows"}


def test_physical_for_raw_names_the_button_by_its_own_job():
    assert controls.physical_for_raw(DS, "b1") == "circle"
    assert controls.physical_for_raw(DS, "a4") == "l2"
    assert controls.physical_for_raw(DS, "b5") == "ps"  # found, but the page says it can't be changed
    assert controls.physical_for_raw(DS, "b99") is None


def test_sends_reads_per_physical_button_even_after_a_three_way_loop():
    # v2.18 (ponytail review): physical Cross sends Circle, Circle sends Square,
    # Square sends Cross. Reading per PlayStation button would show every row backwards.
    cur = dict(DS)
    for button, sends in (("cross", "circle"), ("circle", "square"), ("square", "cross")):
        cur = controls.remap(cur, sends, DS[controls.SDL_NAME[button]])
    s = controls.sends_by_button(DS, cur)
    assert (s["cross"], s["circle"], s["square"]) == ("circle", "square", "cross")
    assert s["triangle"] == "triangle" and s["l2"] == "l2"
    assert "touchpad" not in s  # a pad without the input gets no row
    assert len(set(cur[k] for k in ("a", "b", "x", "y"))) == 4  # still no duplicates


def test_assigning_a_button_its_own_job_back_undoes_the_swap():
    cur = controls.remap(DS, "cross", "b1")  # Circle sends Cross (and Cross sends Circle)
    assert controls.sends_by_button(DS, cur)["circle"] == "cross"
    back = controls.remap(cur, "circle", "b1")
    assert controls.sends_by_button(DS, back)["circle"] == "circle"
    assert controls.sends_by_button(DS, back)["cross"] == "cross"
