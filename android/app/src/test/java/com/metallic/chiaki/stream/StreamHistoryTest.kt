// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class StreamHistoryTest
{
	private fun StreamHistory.tick(i: Int, shown: Long, lost: Long, rttUs: Long = 24_000) = push(40_000, 18_200, rttUs, shown, lost, 1000L + i * 5000L)

	@Test
	fun numbersAreWhatHappenedBetweenTwoSamples()
	{
		val h = StreamHistory()
		h.tick(0, 100, 7)
		assertNull(h.lostLastMinute) // one sample says nothing yet
		h.tick(1, 400, 9)
		assertEquals(60.0, h.fps.last(), 0.001)
		assertEquals(24.0, h.rttMs.last(), 0.001)
		assertEquals(18.2, h.mbps.last(), 0.001)
		assertEquals(2, h.lostLastMinute)
	}

	@Test
	fun keepsOneMinuteAndForgetsOnClear()
	{
		val h = StreamHistory()
		for(i in 0..30) h.tick(i, i * 300L, i.toLong())
		assertEquals(StreamHistory.KEEP, h.fps.size)
		assertEquals(12, h.lostLastMinute)
		h.clear()
		h.tick(40, 5, 0) // the next session's counters start again
		assertTrue(h.fps.isEmpty())
	}

	@Test
	fun timeAwayIsNotASlowFrameRate()
	{
		val h = StreamHistory()
		h.tick(0, 0, 0); h.tick(1, 300, 0); h.tick(9, 320, 0)
		assertEquals(1, h.fps.size)
		h.tick(10, 620, 0)
		assertEquals(60.0, h.fps.last(), 0.001)
	}

	@Test
	fun weakOnlyWhenLossGoesOn()
	{
		val h = StreamHistory()
		h.tick(0, 0, 0); h.tick(1, 300, 3)
		assertFalse(h.weak) // one bad moment
		h.tick(2, 600, 4)
		assertTrue(h.weak)
		h.tick(3, 900, 4)
		assertFalse(h.weak)
	}

	@Test
	fun sleepTimerAndBatterySteps()
	{
		assertEquals(listOf(30, 60, 90, 0), generateSequence(StreamMenu.nextTimer(0)) { StreamMenu.nextTimer(it) }.take(4).toList())
		assertEquals(listOf(0, 1, 1, 2), listOf(21, 20, 9, 8).map { StreamHud.batteryStep(it) })
	}
}
