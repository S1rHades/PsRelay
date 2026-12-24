// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.session

import android.view.KeyEvent
import com.metallic.chiaki.lib.ControllerState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** PSRelay v2.24: button mapping on the TV, the same swaps as Windows (tests/test_controls.py). */
class ButtonMapTest
{
	@Test
	fun aShieldsDualSenseSendsCreateAndTheTouchpad()
	{
		val on = { key: Int, product: Int, maker: String -> ButtonMap.onShield(key, 0x054C, product, maker) }
		assertEquals("share", on(KeyEvent.KEYCODE_BACK, 0x0CE6, "NVIDIA"))
		assertEquals("touchpad", on(KeyEvent.KEYCODE_BUTTON_SELECT, 0x0DF2, "NVIDIA"))
		assertNull(on(KeyEvent.KEYCODE_BUTTON_A, 0x0CE6, "NVIDIA"))
		assertNull(on(KeyEvent.KEYCODE_BACK, 0x0CE6, "Google")) // another TV
		assertNull(on(KeyEvent.KEYCODE_BACK, 0x09CC, "NVIDIA")) // a DualShock 4
		assertNull(ButtonMap.onShield(KeyEvent.KEYCODE_BACK, 0x0955, 0x7217, "NVIDIA")) // the SHIELD's own remote
	}

	@Test
	fun assigningSwapsWithTheButtonThatHadTheJob()
	{
		val m = ButtonMap.assign(emptyMap(), "cross", "circle")
		assertEquals(mapOf("cross" to "circle", "circle" to "cross"), m)
		// Undo: Cross back to Cross puts Circle back too, and the map is empty again.
		assertEquals(emptyMap<String, String>(), ButtonMap.assign(m, "cross", "cross"))
	}

	@Test
	fun aThreeWayLoopReadsPerButton()
	{
		var m = ButtonMap.assign(emptyMap(), "cross", "circle")
		m = ButtonMap.assign(m, "cross", "square")
		// Cross sends Square, Square took Cross's last job (Circle), Circle still sends Cross.
		assertEquals("square", ButtonMap.sends(m, "cross"))
		assertEquals("circle", ButtonMap.sends(m, "square"))
		assertEquals("cross", ButtonMap.sends(m, "circle"))
		// Every job is still on exactly one button.
		assertEquals(ButtonMap.KEYS.toSet(), ButtonMap.KEYS.map { ButtonMap.sends(m, it) }.toSet())
	}

	@Test
	fun sendingAJobTheTvKeepsGivesTheOldJobToNoOne()
	{
		val m = ButtonMap.assign(emptyMap(), "l3", "ps")
		assertEquals(mapOf("l3" to "ps"), m)
		val m2 = ButtonMap.assign(m, "r3", "ps")
		assertEquals("ps", ButtonMap.sends(m2, "r3"))
		assertEquals("r3", ButtonMap.sends(m2, "l3"))
	}

	@Test
	fun aJobAlreadyGivenToNoOneIsntTakenFromAnotherButton()
	{
		// Create sends the touchpad, so no button sends Create. Cross then taking Create
		// leaves Create's touchpad mapping alone (the page said "No button sends Cross then").
		val m = ButtonMap.assign(ButtonMap.assign(emptyMap(), "share", "touchpad"), "cross", "share")
		assertEquals(mapOf("share" to "touchpad", "cross" to "share"), m)
	}

	@Test
	fun pressesMoveToTheJobAfterTheKeyTable()
	{
		val m = ButtonMap.assign(ButtonMap.assign(emptyMap(), "share", "touchpad"), "l1", "r2")
		val s = ButtonMap.apply(m, ControllerState(buttons = ControllerState.BUTTON_SHARE or ControllerState.BUTTON_L1))
		assertEquals(ControllerState.BUTTON_TOUCHPAD, s.buttons)
		assertEquals(255, s.r2State.toInt())
		// R2 swapped onto L1: its pressure counts as an L1 press past a quarter.
		val t = ButtonMap.apply(m, ControllerState(r2State = 200U))
		assertEquals(ControllerState.BUTTON_L1, t.buttons)
		assertEquals(0, t.r2State.toInt())
		// No map: the state goes through untouched.
		val u = ControllerState(buttons = ControllerState.BUTTON_CROSS)
		assertEquals(u, ButtonMap.apply(emptyMap(), u))
	}

	@Test
	fun theKeyTableKnowsTheSwapSettingAndTheDpad()
	{
		assertEquals("cross", ButtonMap.physicalFor(KeyEvent.KEYCODE_BUTTON_A, false))
		assertEquals("circle", ButtonMap.physicalFor(KeyEvent.KEYCODE_BUTTON_A, true))
		assertEquals("up", ButtonMap.physicalFor(KeyEvent.KEYCODE_DPAD_UP, false))
		assertNull(ButtonMap.buttonFor(KeyEvent.KEYCODE_DPAD_UP, false)) // a remote's D-pad never presses
		assertEquals("ps", ButtonMap.physicalFor(KeyEvent.KEYCODE_BUTTON_MODE, false))
		assertNull(ButtonMap.physicalFor(KeyEvent.KEYCODE_BACK, false))
	}
}
