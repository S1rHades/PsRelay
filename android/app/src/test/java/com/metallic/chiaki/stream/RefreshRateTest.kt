// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RefreshRateTest
{
	private fun tv(vararg hz: Float) = hz.mapIndexed { i, r -> ScreenMode(i + 1, 3840, 2160, r) }

	@Test fun whichRatesAreEven()
	{
		for(hz in listOf(30f, 59.94f, 60f, 119.88f, 120f)) assertTrue("$hz", RefreshRate.even(hz, 30))
		for(hz in listOf(23.976f, 24f, 25f, 50f, 100f, 144f)) assertFalse("$hz", RefreshRate.even(hz, 30))
		for(hz in listOf(59.94f, 60f, 120f)) assertTrue("$hz", RefreshRate.even(hz, 60))
		for(hz in listOf(30f, 50f, 90f)) assertFalse("$hz", RefreshRate.even(hz, 60))
	}

	@Test fun anEvenRateIsKept()
	{
		val modes = tv(59.94f, 60f, 50f, 120f)
		assertEquals(modes[1], RefreshRate.pick(modes, modes[1], 30))
		assertEquals(modes[3], RefreshRate.pick(modes, modes[3], 60))
	}

	@Test fun fiftyHertzGoesToThePs5sRate()
	{
		val modes = tv(24f, 30f, 50f, 60f, 59.94f, 120f)
		assertEquals(modes[4], RefreshRate.pick(modes, modes[2], 30))
		assertEquals(modes[4], RefreshRate.pick(modes, modes[2], 60))
	}

	@Test fun theResolutionNeverChanges()
	{
		// 4K at 50 or 30 Hz only (HDMI 1.4), and 60 Hz at 1080p.
		val modes = tv(50f, 30f) + ScreenMode(9, 1920, 1080, 60f)
		assertEquals(modes[1], RefreshRate.pick(modes, modes[0], 30))
		assertEquals(null, RefreshRate.pick(modes, modes[0], 60))
	}
}
