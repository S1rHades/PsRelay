// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

/**
 * PSRelay v1.69: auto bitrate, the same rules as Windows (psrelay/core/autobitrate.py).
 * The Bitrate setting is the most PSRelay asks for; the rate that holds is
 * learned per console and route. A drop mid-stream steps down 5 Mbps for the
 * reconnect; v1.84: a stream without a drop climbs a step per 2 minutes
 * played (unrepaired frames no longer step down: the line's own loss kept the
 * rate at 20 while another app ran 40 on it, 7 Dec). Never below 15.
 */
object AutoBitrate
{
	const val STEP = 5
	const val FLOOR = 15
	const val MIN_PLAYED_S = 60.0
	const val CLIMB_EVERY_S = 120.0
	const val HEADROOM = 1.25
	const val GRADUAL_LOSSY = 2

	private fun clamp(v: Int, max: Int) = v.coerceIn(minOf(FLOOR, max), max)

	fun startMbps(max: Int, learned: Int) = clamp(if(learned > 0) learned else max, max)

	/** A drop: one step down, or lower, to near what the stream measured before
	 *  it (+25%, rounded up to a step); v1.71, as on Windows. */
	fun afterDrop(current: Int, max: Int, measuredMbps: Double = 0.0): Int
	{
		var new = current - STEP
		if(measuredMbps > 0)
			new = minOf(new, Math.ceil(measuredMbps * HEADROOM / STEP - 1e-9).toInt() * STEP)
		return clamp(new, max)
	}

	/** v1.72, as on Windows (autobitrate.gradual_loss): a drop counts as loss
	 *  that built up when 2 of the last 4 stats lines with pictures lost frames;
	 *  after a sudden cliff the rate stays. Fewer than 2 lines: can't tell, true. */
	fun gradualLoss(lossy: Int, playing: Int) = playing < 2 || lossy >= GRADUAL_LOSSY

	/** The rate for the next stream, and why ("" = unchanged). [unrepaired] is
	 *  logged only (v1.84). */
	@Suppress("UNUSED_PARAMETER")
	fun afterStream(current: Int, max: Int, playedS: Double, unrepaired: Long, drops: Int): Pair<Int, String>
	{
		val cur = clamp(current, max)
		if(playedS < MIN_PLAYED_S || drops > 0 || cur >= max)
			return cur to ""
		val steps = maxOf(1, (playedS / CLIMB_EVERY_S).toInt())
		val new = clamp(cur + steps * STEP, max)
		if(new == cur)
			return cur to ""
		return new to "%.0f minutes without a drop at %d Mbps: %d Mbps next time".format(playedS / 60, cur, new)
	}

	fun learnedKey(away: Boolean) = if(away) "auto_away_mbps" else "auto_home_mbps"
}
