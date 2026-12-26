// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.session

import android.view.InputDevice
import android.view.MotionEvent
import com.metallic.chiaki.lib.ControllerState
import kotlin.math.roundToInt

/**
 * PSRelay v2.52: the fingers on a controller's own touchpad (DualSense,
 * DualShock 4). Android turns that touchpad into a mouse; only while the stream
 * holds the pointer capture (StreamActivity) does it report where each finger
 * is, as SOURCE_TOUCHPAD events in the touchpad's own units.
 */
class PadTouchpad
{
	companion object
	{
		// The PS5's touchpad, as on Windows (TOUCH_MAX_X/Y in engine/psrelay_engine.c).
		const val MAX_X = 1919
		const val MAX_Y = 1079

		/** `v` on an axis from `min` to `max`, on one from 0 to `top`. */
		fun scale(v: Float, min: Float, max: Float, top: Int): UShort =
			(if(max > min) (v - min) / (max - min) * top else v).roundToInt().coerceIn(0, top).toUShort()
	}

	val state = ControllerState()
	private val touches = mutableMapOf<Int, UByte>() // Android's pointer id -> the PS5's touch id

	/** True when the event was a touchpad's, and `state` has what it says. */
	fun onEvent(event: MotionEvent): Boolean
	{
		if(!event.isFromSource(InputDevice.SOURCE_TOUCHPAD))
			return false
		when(event.actionMasked)
		{
			MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
				if(event.actionMasked == MotionEvent.ACTION_DOWN)
					lift() // the first finger: none of an earlier swipe can still be down
				val i = event.actionIndex
				state.startTouch(x(event, i), y(event, i))?.let { touches[event.getPointerId(i)] = it }
			}
			MotionEvent.ACTION_MOVE ->
				for(i in 0 until event.pointerCount)
					touches[event.getPointerId(i)]?.let { state.setTouchPos(it, x(event, i), y(event, i)) }
			MotionEvent.ACTION_POINTER_UP -> touches.remove(event.getPointerId(event.actionIndex))?.let { state.stopTouch(it) }
			MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> lift()
		}
		// Where the click comes with the touchpad and not as a key (a SHIELD sends Select, see ButtonMap.onShield).
		val click = event.buttonState and MotionEvent.BUTTON_PRIMARY != 0 && event.actionMasked != MotionEvent.ACTION_CANCEL
		state.buttons = if(click) ControllerState.BUTTON_TOUCHPAD else 0U
		return true
	}

	/** No finger and no click: the menu opened, or the app was left. */
	fun release()
	{
		lift()
		state.buttons = 0U
	}

	private fun lift()
	{
		touches.values.forEach { state.stopTouch(it) }
		touches.clear()
	}

	private fun x(e: MotionEvent, i: Int) = range(e, MotionEvent.AXIS_X).let { (min, max) -> scale(e.getX(i), min, max, MAX_X) }
	private fun y(e: MotionEvent, i: Int) = range(e, MotionEvent.AXIS_Y).let { (min, max) -> scale(e.getY(i), min, max, MAX_Y) }

	// The touchpad's axis, not the left stick's of the same name. A DualSense's own units are the PS5's.
	private fun range(e: MotionEvent, axis: Int): Pair<Float, Float> =
		e.device?.getMotionRange(axis, InputDevice.SOURCE_TOUCHPAD)?.let { it.min to it.max }
			?: (0f to (if(axis == MotionEvent.AXIS_X) MAX_X else MAX_Y).toFloat())
}
