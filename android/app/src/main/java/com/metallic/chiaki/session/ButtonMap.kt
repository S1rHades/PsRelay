// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.session

import android.view.KeyEvent
import com.metallic.chiaki.lib.ControllerState
import org.json.JSONObject

/**
 * PSRelay v2.24: button mapping on Android TV, the same model as Windows
 * (psrelay/core/controls.py). A button is named by the PS5 job the key table
 * gives it (StreamInput, after the Cross/Circle swap setting), and the map
 * says what that button sends instead. Assigning swaps with whatever sent the
 * job before, so every job stays on some button. Saved per controller
 * (vendor:product), as Windows saves it per controller.
 */
object ButtonMap
{
	/** Every PS5 job, in the order the page groups them (padfig.js GROUPS). */
	val KEYS = listOf("cross", "circle", "square", "triangle", "up", "down", "left", "right",
		"l1", "r1", "l2", "r2", "l3", "r3", "share", "options", "touchpad", "ps")

	/** Jobs no Android TV key can press: the TV keeps PS (Home), the touchpad is a pointer. */
	val TV_KEEPS = setOf("ps", "touchpad")

	val LABEL = mapOf("cross" to "Cross", "circle" to "Circle", "square" to "Square", "triangle" to "Triangle",
		"up" to "Up", "down" to "Down", "left" to "Left", "right" to "Right", "l1" to "L1", "r1" to "R1",
		"l2" to "L2", "r2" to "R2", "l3" to "L3", "r3" to "R3", "share" to "Create", "options" to "Options",
		"touchpad" to "Touchpad", "ps" to "PS")

	val BIT: Map<String, UInt> = mapOf(
		"cross" to ControllerState.BUTTON_CROSS, "circle" to ControllerState.BUTTON_MOON,
		"square" to ControllerState.BUTTON_BOX, "triangle" to ControllerState.BUTTON_PYRAMID,
		"up" to ControllerState.BUTTON_DPAD_UP, "down" to ControllerState.BUTTON_DPAD_DOWN,
		"left" to ControllerState.BUTTON_DPAD_LEFT, "right" to ControllerState.BUTTON_DPAD_RIGHT,
		"l1" to ControllerState.BUTTON_L1, "r1" to ControllerState.BUTTON_R1,
		"l3" to ControllerState.BUTTON_L3, "r3" to ControllerState.BUTTON_R3,
		"share" to ControllerState.BUTTON_SHARE, "options" to ControllerState.BUTTON_OPTIONS,
		"touchpad" to ControllerState.BUTTON_TOUCHPAD, "ps" to ControllerState.BUTTON_PS)

	/** The key table for buttons (not the D-pad or triggers): the one StreamInput uses. */
	fun buttonFor(keyCode: Int, swapCrossMoon: Boolean): String? = when(keyCode)
	{
		KeyEvent.KEYCODE_BUTTON_A -> if(swapCrossMoon) "circle" else "cross"
		KeyEvent.KEYCODE_BUTTON_B -> if(swapCrossMoon) "cross" else "circle"
		KeyEvent.KEYCODE_BUTTON_X -> if(swapCrossMoon) "triangle" else "square"
		KeyEvent.KEYCODE_BUTTON_Y -> if(swapCrossMoon) "square" else "triangle"
		KeyEvent.KEYCODE_BUTTON_L1 -> "l1"
		KeyEvent.KEYCODE_BUTTON_R1 -> "r1"
		KeyEvent.KEYCODE_BUTTON_THUMBL -> "l3"
		KeyEvent.KEYCODE_BUTTON_THUMBR -> "r3"
		KeyEvent.KEYCODE_BUTTON_SELECT -> "share"
		KeyEvent.KEYCODE_BUTTON_START -> "options"
		KeyEvent.KEYCODE_BUTTON_C, KeyEvent.KEYCODE_BUTTON_MODE -> "ps"
		else -> null
	}

	/**
	 * v2.41: a SHIELD reports a DualSense's Create as Back and its touchpad's
	 * click as Select, so Create opened the stream menu and the touchpad sent
	 * Create. Null for every other key, controller and TV: the table above is
	 * right for those. The remote's Back still opens the menu, and so does
	 * holding Options.
	 */
	fun onShield(keyCode: Int, vendor: Int, product: Int, maker: String): String? = when
	{
		!maker.equals("NVIDIA", true) || vendor != 0x054C || product !in DUALSENSE -> null
		keyCode == KeyEvent.KEYCODE_BACK -> "share"
		keyCode == KeyEvent.KEYCODE_BUTTON_SELECT -> "touchpad"
		else -> null
	}
	private val DUALSENSE = setOf(0x0CE6, 0x0DF2) // and the Edge

	fun onShield(event: KeyEvent) = event.device?.let { onShield(event.keyCode, it.vendorId, it.productId, android.os.Build.MANUFACTURER) }

	/** Which button a controller key is, for "press the button you want to change". */
	fun physicalFor(keyCode: Int, swapCrossMoon: Boolean): String? = buttonFor(keyCode, swapCrossMoon) ?: when(keyCode)
	{
		KeyEvent.KEYCODE_BUTTON_L2 -> "l2"
		KeyEvent.KEYCODE_BUTTON_R2 -> "r2"
		KeyEvent.KEYCODE_DPAD_UP -> "up"
		KeyEvent.KEYCODE_DPAD_DOWN -> "down"
		KeyEvent.KEYCODE_DPAD_LEFT -> "left"
		KeyEvent.KEYCODE_DPAD_RIGHT -> "right"
		else -> null
	}

	/** Button -> what it sends, from the saved JSON; only real changes are kept. */
	fun parse(json: JSONObject?): Map<String, String>
	{
		if(json == null)
			return emptyMap()
		return json.keys().asSequence().mapNotNull { k ->
			val v = json.optString(k)
			if(k in KEYS && v in KEYS && k != v) k to v else null
		}.toMap()
	}

	fun toJson(map: Map<String, String>) = JSONObject().also { o -> map.forEach { (k, v) -> o.put(k, v) } }

	/** What `button` sends now. */
	fun sends(map: Map<String, String>, button: String) = map[button] ?: button

	/**
	 * `button` now sends `job`. The button that sent `job` takes `button`'s old
	 * job, the same swap as Windows (controls.remap), so nothing is lost. PS
	 * and the touchpad have no key on a TV: sending one of those gives the
	 * button's old job to no one (the page says so before it happens).
	 */
	fun assign(map: Map<String, String>, button: String, job: String): Map<String, String>
	{
		require(button in KEYS && job in KEYS)
		val old = sends(map, button)
		// No button sends `job` (it went to PS or the touchpad earlier): nothing to swap.
		val owner = KEYS.firstOrNull { sends(map, it) == job }
		val out = KEYS.associateWith { sends(map, it) }.toMutableMap()
		out[button] = job
		if(owner != null && owner != button && owner !in TV_KEEPS)
			out[owner] = old
		return out.filter { (k, v) -> k != v }
	}

	/**
	 * The state the PS5 gets: each button's press moves to the job it sends.
	 * Runs after the key table, so the Cross/Circle swap setting still applies
	 * first. L2/R2 keep their pressure when they go to L2/R2; a trigger sent to
	 * a button counts as pressed past a quarter.
	 */
	fun apply(map: Map<String, String>, s: ControllerState): ControllerState
	{
		if(map.isEmpty())
			return s
		val analog = { k: String -> when(k) { "l2" -> s.l2State; "r2" -> s.r2State; else -> null } }
		val pressed = { k: String -> analog(k)?.let { it > 64U } ?: (s.buttons and (BIT[k] ?: 0U) != 0U) }
		var buttons = s.buttons
		var l2 = s.l2State
		var r2 = s.r2State
		for(k in map.keys)
		{
			buttons = buttons and (BIT[k] ?: 0U).inv()
			if(k == "l2") l2 = 0U
			if(k == "r2") r2 = 0U
		}
		for((k, v) in map)
		{
			val level: UByte = analog(k) ?: if(pressed(k)) UByte.MAX_VALUE else 0U
			when(v)
			{
				"l2" -> l2 = maxOf(l2, level)
				"r2" -> r2 = maxOf(r2, level)
				else -> if(pressed(k)) buttons = buttons or (BIT[v] ?: 0U)
			}
		}
		return s.copy(buttons = buttons, l2State = l2, r2State = r2)
	}

	fun deviceKey(vendor: Int, product: Int) = "%04x:%04x".format(vendor, product)
}
