// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

/**
 * PSRelay v1.69: auto bitrate, the same rules as Windows (psrelay/core/autobitrate.py).
 * The Bitrate setting is the most PSRelay asks for; the rate that holds is
 * learned per console and route. A drop mid-stream steps down 5 Mbps for the
 * reconnect; lasting damage (6+ unrepaired frames per 10 min over a minute or
 * more) steps down at the end; 10+ clean minutes step back up. Never below 15.
 */
object AutoBitrate
{
	const val STEP = 5
	const val FLOOR = 15
	const val MIN_PLAYED_S = 60.0
	const val UP_PLAYED_S = 600.0
	const val DOWN_PER_10MIN = 6.0
	const val UP_MAX_UNREPAIRED = 1L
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

	/** The rate for the next stream, and why ("" = unchanged). */
	fun afterStream(current: Int, max: Int, playedS: Double, unrepaired: Long, drops: Int): Pair<Int, String>
	{
		val cur = clamp(current, max)
		if(playedS < MIN_PLAYED_S || drops > 0)
			return cur to ""
		val per10 = unrepaired * 600.0 / playedS
		if(per10 >= DOWN_PER_10MIN)
		{
			val new = clamp(cur - STEP, max)
			return if(new != cur) new to "%.1f unrepaired frames per 10 min at %d Mbps: %d Mbps next time".format(per10, cur, new) else cur to ""
		}
		if(playedS >= UP_PLAYED_S && unrepaired <= UP_MAX_UNREPAIRED && cur < max)
		{
			val new = clamp(cur + STEP, max)
			return new to "%.0f clean minutes at %d Mbps: trying %d Mbps next time".format(playedS / 60, cur, new)
		}
		return cur to ""
	}

	fun learnedKey(away: Boolean) = if(away) "auto_away_mbps" else "auto_home_mbps"
}
