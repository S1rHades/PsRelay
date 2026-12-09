// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

/**
 * PSRelay v1.71: the auto refresh, as on Windows (v1.64, psrelay/core/report.py
 * TargetRecoveryWatch; same numbers, same tests).
 *
 * After lasting loss the PS5 cuts its bitrate target, and once the network is
 * fine again it doesn't climb back (4 Dec: five clean minutes at 7.5 of 40
 * Mbps). Nothing in the protocol is known to raise it; a fresh session starts
 * at the asked rate again. So when the target has stayed below 60% of the
 * asked bitrate with a clean network (no loss told to the PS5, round trip
 * back to normal) for 2 minutes, this says it's time, at a quiet moment
 * (little video moving, e.g. a menu) so the few seconds of reconnecting land
 * where they matter least; after 10 minutes it doesn't wait for one. Fed every
 * 5 s; says once per session (a fresh one starts at full rate).
 *
 * v1.81: not while the target is climbing back by itself (up 2.5% of the asked
 * bitrate or more over the last 60 s). 7 Dec: the PS5 climbed 8.4 -> 19.4 of
 * 20 Mbps in 10 minutes on its own; a refresh fired mid-climb through PSN cost
 * about 4 minutes of failed reconnects.
 */
class TargetRecovery(val askedKbps: Int)
{
	companion object
	{
		const val LOW = 0.6
		const val CLEAN_S = 120.0
		const val LATEST_S = 600.0
		const val QUIET_LINES = 2
		const val RTT_RISE = 1.3
		const val CLIMB = 0.025
		const val CLIMB_LINES = 12
		const val STEP_S = 5.0

		/** At most 3 refreshes per stream, 10 minutes apart (as on Windows). */
		const val MAX_REFRESHES = 3
		const val REFRESH_GAP_MS = 600_000L

		/** The earliest time (elapsedRealtime ms) the next refresh may happen, given
		 *  the earlier ones this stream; Long.MAX_VALUE: no more. */
		fun notBefore(refreshes: List<Long>): Long = when
		{
			refreshes.size >= MAX_REFRESHES -> Long.MAX_VALUE
			refreshes.isEmpty() -> 0L
			else -> refreshes.last() + REFRESH_GAP_MS
		}
	}

	var lowS = 0.0
		private set
	private var quietLines = 0
	private var rttMin = 0.0
	private var lastSent = -1L
	private var told = false
	private val targets = ArrayDeque<Int>()

	/** v1.86: the refresh was called off (the internet was losing packets):
	 *  watch a full window again before the next one. */
	fun retryLater()
	{
		told = false
		lowS = 0.0
		quietLines = 0
	}

	/** The PS5 is raising its target by itself (it will get there without a refresh). */
	fun climbing(): Boolean =
		targets.size > CLIMB_LINES && targets.last() - targets.first() >= askedKbps * CLIMB

	/** True exactly when a fresh session would restore the bitrate.
	 *  targetKbps: the PS5's target (0 until it reports one); mbps: video
	 *  arriving now; lossSent: loss reports told to the PS5 so far. */
	fun feed(targetKbps: Int, mbps: Double, lossSent: Long, rttMs: Double): Boolean
	{
		targets.addLast(targetKbps)
		while(targets.size > CLIMB_LINES + 1)
			targets.removeFirst()
		if(rttMs > 0 && (rttMin == 0.0 || rttMs < rttMin))
			rttMin = rttMs
		val lossy = lastSent >= 0 && lossSent > lastSent
		lastSent = lossSent
		val rttOk = rttMs <= 0 || rttMin <= 0 || rttMs <= rttMin * RTT_RISE + 5
		val low = targetKbps > 0 && askedKbps > 0 && targetKbps < askedKbps * LOW
		if(told || !low || lossy || !rttOk)
		{
			lowS = 0.0
			quietLines = 0
			return false
		}
		lowS += STEP_S
		quietLines = if(mbps < minOf(3.0, targetKbps / 2000.0)) quietLines + 1 else 0
		if(climbing())
			return false // on its way back up: a reconnect would only interrupt it
		if(lowS >= LATEST_S || (lowS >= CLEAN_S && quietLines >= QUIET_LINES))
		{
			told = true
			return true
		}
		return false
	}
}
