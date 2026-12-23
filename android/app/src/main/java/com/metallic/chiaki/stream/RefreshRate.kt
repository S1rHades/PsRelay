// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

import kotlin.math.abs
import kotlin.math.roundToInt

/** One of the TV's display modes (android.view.Display.Mode, which unit tests can't create). */
data class ScreenMode(val id: Int, val width: Int, val height: Int, val hz: Float)

/**
 * PSRelay v2.32: which refresh rate the TV should run at for a stream.
 *
 * At 50 Hz a 30 fps game can't be shown evenly: some pictures stay up for one
 * refresh and others for two, which looks like stutter on every camera pan.
 */
object RefreshRate
{
	/** Every picture stays up for the same number of refreshes. 59.94 and 60 Hz both count, for 29.97 and 30 fps. */
	fun even(hz: Float, fps: Int): Boolean
	{
		val repeats = (hz / fps).roundToInt()
		return repeats >= 1 && abs(hz / (repeats * fps) - 1f) < 0.005f
	}

	/**
	 * The mode to ask for, at the resolution the TV already uses, or null when
	 * none is even. The current mode if it is: a change blanks an HDMI TV for a
	 * second or two. Otherwise the nearest to 59.94 Hz: the PS5 really sends
	 * 29.97 or 59.94 pictures a second (29.966 measured in the TV logs).
	 */
	fun pick(modes: List<ScreenMode>, current: ScreenMode, fps: Int): ScreenMode? =
		if(even(current.hz, fps)) current
		else modes.filter { it.width == current.width && it.height == current.height && even(it.hz, fps) }
			.minByOrNull { abs(it.hz - 59.94f) }
}
