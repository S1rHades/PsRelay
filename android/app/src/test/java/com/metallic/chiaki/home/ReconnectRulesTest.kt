// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The TV's reconnect rules, as Windows' watchdog has them (tests/test_watchdog.py). */
class ReconnectRulesTest
{
	private val window = 120_000L

	@Test fun dropsBackOffAndGiveUpAfterMaxRecoveries()
	{
		val r = ReconnectRules()
		val delays = (1..3).map { r.next(it * 1000L, drop = true, played = true, everPlayed = true, away = false, max = 3, windowMs = window) }
		assertEquals(listOf(1000L, 2000L, 4000L), delays.map { it.delayMs })
		assertEquals(listOf(1, 2, 3), delays.map { it.attempt })
		assertTrue(delays.all { it.countsAsDrop && it.gaveUp == null })
		assertNotNull(r.next(4000L, drop = true, played = true, everPlayed = true, away = false, max = 3, windowMs = window).gaveUp)
	}

	@Test fun oldDropsAgeOutOnceAPictureHasShown()
	{
		val r = ReconnectRules()
		repeat(3) { r.next(1000L, drop = true, played = true, everPlayed = true, away = false, max = 3, windowMs = window) }
		val later = r.next(1000L + window, drop = true, played = true, everPlayed = true, away = false, max = 3, windowMs = window)
		assertNull(later.gaveUp)
		assertEquals(1, later.attempt)
	}

	@Test fun throughPsnTheFirstConnectGetsFiveTriesFourToTwelveSecondsApart()
	{
		val r = ReconnectRules()
		val steps = (1..5).map { r.next(it * 1000L, drop = true, played = false, everPlayed = false, away = true, max = 2, windowMs = window) }
		assertEquals(listOf(4000L, 8000L, 12000L, 12000L, 12000L), steps.map { it.delayMs })
		assertTrue(steps.none { it.countsAsDrop })
		assertNotNull(r.next(6000L, drop = true, played = false, everPlayed = false, away = true, max = 2, windowMs = window).gaveUp)
	}

	@Test fun aFailedReconnectAfterADropHasItsOwnAllowance()
	{
		val r = ReconnectRules()
		r.next(0L, drop = true, played = true, everPlayed = true, away = true, max = 3, windowMs = window)
		val tries = (1..5).map { r.next(it * 1000L, drop = true, played = false, everPlayed = true, away = true, max = 3, windowMs = window) }
		assertEquals(listOf(10000L, 20000L, 20000L, 20000L, 20000L), tries.map { it.delayMs })
		assertEquals(listOf(2, 3, 4, 5, 6), tries.map { it.attempt })
		assertEquals("Gave up after 6 tries to reconnect.", r.next(6000L, drop = true, played = false, everPlayed = true, away = true, max = 3, windowMs = window).gaveUp)
		r.reset()
		assertNull(r.next(7000L, drop = true, played = true, everPlayed = true, away = true, max = 3, windowMs = window).gaveUp)
	}

	@Test fun aManualReconnectIsNoDrop()
	{
		val r = ReconnectRules()
		assertEquals(ReconnectRules.Step(0L, 0), r.next(0L, drop = false, played = true, everPlayed = true, away = false, max = 3, windowMs = window))
		assertEquals(ReconnectRules.Step(4000L, 0), r.next(0L, drop = false, played = true, everPlayed = true, away = true, max = 3, windowMs = window))
	}
}
