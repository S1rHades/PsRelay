// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

/** PSRelay v2.31: the Windows engine's rule for a GPU too slow for FSR (step_down
 *  in engine/psrelay_engine.c): about 3 s of pictures in a row that each took
 *  more than 80% of a frame's time to draw. One fast picture starts the count again. */
class SlowDraws(private val fps: Int)
{
	private var slow = 0

	/** True once it's time to turn FSR off. */
	fun add(drawMs: Double): Boolean
	{
		slow = if(drawMs > 1000.0 / fps * 0.8) slow + 1 else 0
		return slow > fps * 3
	}
}
