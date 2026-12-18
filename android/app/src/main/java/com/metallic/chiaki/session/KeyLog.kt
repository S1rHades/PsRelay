// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.session

/**
 * PSRelay v2.19: one log line the first time each button is pressed in a
 * stream, with Android's key code, the raw scan code and the device it came
 * from, so an uploaded TV log shows how the TV maps a controller (the Shield
 * maps the DualSense its own way). Pure Kotlin so it can be unit tested.
 */
class KeyLog(private val max: Int = MAX_LINES)
{
	companion object
	{
		const val MAX_LINES = 40

		fun line(keyName: String, keyCode: Int, scanCode: Int, device: String, vendor: Int, product: Int,
				fromGamepad: Boolean, psrelayDoes: String): String =
			"button: %s (key %d, scan 0x%x) from %s \"%s\" vendor=0x%04x product=0x%04x -> %s".format(
				keyName, keyCode, scanCode, if(fromGamepad) "controller" else "remote", device, vendor, product, psrelayDoes)
	}

	private val seen = mutableSetOf<Triple<Int, Int, Int>>()

	/** True the first time this (device, key, scan code) is seen, until max lines. */
	fun first(deviceId: Int, keyCode: Int, scanCode: Int): Boolean
	{
		if(seen.size >= max)
			return false
		return seen.add(Triple(deviceId, keyCode, scanCode))
	}
}
