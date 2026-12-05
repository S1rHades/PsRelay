// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.view.KeyEvent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** PSRelay v1.65: the home screen's input checks and controller, as on Windows. */
class HomeTest
{
	@Test
	fun hostsAreReadLikeWindows()
	{
		// Same cases as tests for psrelay/core/validation.py parse_host.
		assertEquals("192.168.1.20", PsrApi.parseHost(" 192.168.001.020 ").first)
		assertEquals("192.168.1.20", PsrApi.parseHost("http://192.168.1.20:9295/").first)
		assertEquals("ps5-123", PsrApi.parseHost("PS5-123").first)
		assertEquals("An IP address has four numbers, like 192.168.1.20.", PsrApi.parseHost("192.168.1").second)
		assertEquals("Each part of an IP address must be 0 to 255.", PsrApi.parseHost("192.168.1.300").second)
		assertEquals("Enter your console's IP address.", PsrApi.parseHost("  ").second)
		assertNull(PsrApi.parseHost("0.0.0.0").first)
	}

	@Test
	fun pinsAreReadLikeWindows()
	{
		assertEquals("12345678", PsrApi.parsePin("1234 5678").first)
		assertEquals("12345678", PsrApi.parsePin("1234-5678").first)
		assertEquals("The PIN has 8 digits; you entered 3.", PsrApi.parsePin("123").second)
		assertEquals("Enter the 8-digit PIN shown on your PS5.", PsrApi.parsePin("").second)
	}

	@Test
	fun controllerButtonsAreThePagesNavActions()
	{
		// Cross confirms, Circle (and the remote's Back) goes back, Triangle goes to the gear.
		assertEquals("cross", HomeActivity.actionFor(KeyEvent.KEYCODE_BUTTON_A))
		assertEquals("cross", HomeActivity.actionFor(KeyEvent.KEYCODE_DPAD_CENTER))
		assertEquals("circle", HomeActivity.actionFor(KeyEvent.KEYCODE_BUTTON_B))
		assertEquals("circle", HomeActivity.actionFor(KeyEvent.KEYCODE_BACK))
		assertEquals("triangle", HomeActivity.actionFor(KeyEvent.KEYCODE_BUTTON_Y))
		assertEquals("square", HomeActivity.actionFor(KeyEvent.KEYCODE_BUTTON_X))
		assertEquals("options", HomeActivity.actionFor(KeyEvent.KEYCODE_BUTTON_START))
		assertEquals("up", HomeActivity.actionFor(KeyEvent.KEYCODE_DPAD_UP))
		assertNull(HomeActivity.actionFor(KeyEvent.KEYCODE_VOLUME_UP))
	}

	@Test
	fun promptsMatchTheControllerFamily()
	{
		assertEquals("ps5", HomeActivity.family(0x054C, 0x0CE6, "DualSense Wireless Controller"))
		assertEquals("ps4", HomeActivity.family(0x054C, 0x09CC, "Wireless Controller"))
		assertEquals("xbox", HomeActivity.family(0x045E, 0x0B13, "Xbox Wireless Controller"))
		assertEquals("xbox", HomeActivity.family(0x0955, 0x7214, "NVIDIA Controller v01.04"))
		assertEquals("generic", HomeActivity.family(0x1234, 0x0001, "Gamepad"))
	}
}
