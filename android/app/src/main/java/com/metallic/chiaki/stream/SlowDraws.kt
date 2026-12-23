// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

/** PSRelay v2.32: the Windows engine's rule for a GPU too slow for FSR (step_down
 *  in engine/psrelay_engine.c): the time to draw a picture, smoothed, stays
 *  over 80% of a frame's time for about 3 s. Smoothed, so a single quick picture
 *  doesn't start the count again. */
class SlowDraws(private val fps: Int)
{
	private var avgMs = 0.0
	private var slow = 0

	/** True once it's time to turn FSR off. */
	fun add(drawMs: Double): Boolean
	{
		avgMs = avgMs * 0.9 + drawMs * 0.1
		slow = if(avgMs > 1000.0 / fps * 0.8) slow + 1 else 0
		return slow > fps * 3
	}
}
