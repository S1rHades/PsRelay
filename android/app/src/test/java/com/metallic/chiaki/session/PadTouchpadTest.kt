// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.session

import android.view.InputDevice
import android.view.MotionEvent
import com.metallic.chiaki.common.Preferences
import com.metallic.chiaki.lib.ControllerState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

/** PSRelay v2.52: a swipe on the controller's touchpad reaches the PS5. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class PadTouchpadTest
{
	/** `fingers`: pointer id, x, y. */
	private fun event(action: Int, vararg fingers: Triple<Int, Float, Float>, buttons: Int = 0, source: Int = InputDevice.SOURCE_TOUCHPAD): MotionEvent
	{
		val props = Array(fingers.size) { i -> MotionEvent.PointerProperties().also { it.id = fingers[i].first; it.toolType = MotionEvent.TOOL_TYPE_FINGER } }
		val at = Array(fingers.size) { i -> MotionEvent.PointerCoords().also { it.x = fingers[i].second; it.y = fingers[i].third } }
		return MotionEvent.obtain(0L, 0L, action, fingers.size, props, at, 0, buttons, 1f, 1f, 0, 0, source, 0)
	}

	private fun down(s: ControllerState) = s.touches.filter { it.id >= 0 }.map { it.x.toInt() to it.y.toInt() }

	@Test
	fun aSwipeDownGoesFromFingerDownToFingerUp()
	{
		val pad = PadTouchpad()
		assertTrue(pad.onEvent(event(MotionEvent.ACTION_DOWN, Triple(0, 960f, 200f))))
		assertEquals(listOf(960 to 200), down(pad.state))
		val id = pad.state.touches[0].id
		pad.onEvent(event(MotionEvent.ACTION_MOVE, Triple(0, 960f, 800f)))
		assertEquals(listOf(960 to 800), down(pad.state))
		assertEquals(id, pad.state.touches[0].id) // the same finger, so the PS5 sees one swipe
		assertEquals(0U, pad.state.buttons) // a swipe is not a press
		pad.onEvent(event(MotionEvent.ACTION_UP, Triple(0, 960f, 800f)))
		assertEquals(emptyList<Any>(), down(pad.state))
	}

	@Test
	fun twoFingersMoveOnTheirOwn()
	{
		val pad = PadTouchpad()
		pad.onEvent(event(MotionEvent.ACTION_DOWN, Triple(0, 100f, 100f)))
		pad.onEvent(event(MotionEvent.ACTION_POINTER_DOWN or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), Triple(0, 100f, 100f), Triple(1, 1800f, 100f)))
		pad.onEvent(event(MotionEvent.ACTION_MOVE, Triple(0, 200f, 100f), Triple(1, 1700f, 100f)))
		assertEquals(listOf(200 to 100, 1700 to 100), down(pad.state))
		pad.onEvent(event(MotionEvent.ACTION_POINTER_UP, Triple(0, 200f, 100f), Triple(1, 1700f, 100f)))
		assertEquals(listOf(1700 to 100), down(pad.state))
	}

	@Test
	fun theClickAndLettingGo()
	{
		val pad = PadTouchpad()
		pad.onEvent(event(MotionEvent.ACTION_DOWN, Triple(0, 5f, 5f), buttons = MotionEvent.BUTTON_PRIMARY))
		assertEquals(ControllerState.BUTTON_TOUCHPAD, pad.state.buttons)
		pad.release() // the stream menu opened with a finger still down
		assertEquals(0U, pad.state.buttons)
		assertEquals(emptyList<Any>(), down(pad.state))
		pad.onEvent(event(MotionEvent.ACTION_MOVE, Triple(0, 9f, 9f)))
		assertEquals(emptyList<Any>(), down(pad.state))
	}

	@Test
	fun aFingerIsSentToThePs5AndLetGoWithEverythingElse()
	{
		val app = RuntimeEnvironment.getApplication()
		val input = StreamInput(app, Preferences(app))
		var sent: ControllerState? = null
		input.controllerStateChangedCallback = { sent = it }
		assertTrue(input.onTouchpadEvent(event(MotionEvent.ACTION_DOWN, Triple(0, 960f, 200f))))
		assertEquals(listOf(960 to 200), down(sent!!))
		sent = null
		input.releaseAll() // the stream menu opened
		assertEquals(emptyList<Any>(), down(sent!!))
	}

	@Test
	fun onlyATouchpad()
	{
		val pad = PadTouchpad()
		assertFalse(pad.onEvent(event(MotionEvent.ACTION_MOVE, Triple(0, 0.5f, 0.5f), source = InputDevice.SOURCE_JOYSTICK)))
		assertFalse(pad.onEvent(event(MotionEvent.ACTION_HOVER_MOVE, Triple(0, 5f, 5f), source = InputDevice.SOURCE_MOUSE)))
	}

	@Test
	fun aDualShock4sShorterTouchpadFillsThePs5s()
	{
		assertEquals(1079, PadTouchpad.scale(941f, 0f, 941f, 1079).toInt())
		assertEquals(0, PadTouchpad.scale(-3f, 0f, 941f, 1079).toInt())
		assertEquals(1919, PadTouchpad.scale(2000f, 0f, 1919f, 1919).toInt())
	}
}
