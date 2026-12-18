// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

/** After a drop, the stream menu's Reconnect, or a reconnect attempt that failed:
 *  wait, then connect again, or give up. The rules of Windows' watchdog
 *  (core/watchdog.py). No clock and no Android here, so ReconnectRulesTest
 *  checks them (app audit, 18 Dec). */
class ReconnectRules
{
	/** gaveUp != null: end the stream with that. countsAsDrop: a played stream dropped. */
	data class Step(val delayMs: Long, val attempt: Int, val gaveUp: String? = null, val countsAsDrop: Boolean = false)

	private val faultTimes = ArrayList<Long>()
	private var connectFails = 0 // reconnect attempts in a row after a drop that never played (v1.71)

	fun reset()
	{
		connectFails = 0
		faultTimes.clear()
	}

	fun next(now: Long, drop: Boolean, played: Boolean, everPlayed: Boolean, away: Boolean, max: Int, windowMs: Long): Step
	{
		if(drop && !played && max > 0 && everPlayed && faultTimes.isNotEmpty())
		{
			// v1.71, as on Windows (CONNECT_RETRIES): a reconnect attempt after a
			// drop that failed before the picture (PSN registration, no answer to
			// the hole punch) has its own allowance, and through PSN waits 10, 20 s:
			// back-to-back PSN sessions left the PS5 unable to answer (6 Dec).
			connectFails++
			if(connectFails > maxOf(CONNECT_RETRIES, max, if(away) PSN_CONNECT_ATTEMPTS else 0))
				return Step(0, 0, "Gave up after $connectFails tries to reconnect.")
			var delayMs = minOf(8000L, 1000L shl (connectFails - 1))
			if(away)
				delayMs = maxOf(delayMs, minOf(PSN_CONNECT_RETRY_MAX_MS, PSN_CONNECT_RETRY_MS * connectFails))
			return Step(delayMs, faultTimes.size + connectFails)
		}
		if(played)
			connectFails = 0
		var delayMs = 0L
		var attempt = 0
		if(drop)
		{
			// Only once the stream has played do old faults age out (as on
			// Windows): while still connecting every failed attempt counts.
			if(everPlayed)
				faultTimes.removeAll { now - it >= windowMs }
			val cap = if(away && !played && max > 0) maxOf(max, PSN_CONNECT_ATTEMPTS) else max // v1.76, as on Windows
			if(faultTimes.size >= cap)
				return Step(0, 0, "Gave up after ${faultTimes.size} reconnects.")
			faultTimes.add(now)
			attempt = faultTimes.size
			delayMs = minOf(8000L, 1000L shl (attempt - 1))
		}
		if(away)
			delayMs = maxOf(delayMs, minOf(12000L, PSN_SETTLE_MS * maxOf(1, attempt))) // 4, 8, 12, 12 s, as on Windows
		return Step(delayMs, attempt, countsAsDrop = drop && played)
	}

	companion object
	{
		const val PSN_SETTLE_MS = 4000L // let the PS5 close the old PSN session first (as on Windows)
		const val CONNECT_RETRIES = 3 // failed reconnect attempts in a row after a drop, at least (as on Windows)
		// v1.76, as on Windows (core/watchdog.py): through PSN 10 then 20 s after
		// each failed attempt, and at least 5 of them before giving up.
		const val PSN_CONNECT_RETRY_MS = 10000L
		const val PSN_CONNECT_RETRY_MAX_MS = 20000L
		const val PSN_CONNECT_ATTEMPTS = 5
	}
}
