// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import org.junit.Assert.assertEquals
import org.junit.Test

/** The same cases as tests/test_autobitrate.py (Windows). */
class AutoBitrateTest
{
	@Test fun startsAtTheLearnedRateNeverAboveTheSetting()
	{
		assertEquals(40, AutoBitrate.startMbps(40, 0))
		assertEquals(30, AutoBitrate.startMbps(40, 30))
		assertEquals(25, AutoBitrate.startMbps(25, 35))
	}

	@Test fun aDropStepsDownToTheFloor()
	{
		assertEquals(35, AutoBitrate.afterDrop(40, 40))
		assertEquals(15, AutoBitrate.afterDrop(15, 40))
		// v1.71: near what the stream carried (+25%, up to a step), never below 15
		assertEquals(25, AutoBitrate.afterDrop(40, 40, 16.4))
		assertEquals(20, AutoBitrate.afterDrop(35, 40, 13.3))
		assertEquals(35, AutoBitrate.afterDrop(40, 40, 30.0))
		assertEquals(15, AutoBitrate.afterDrop(40, 40, 3.0))
	}

	@Test fun aCliffIsNotGradualLoss()
	{
		assertEquals(true, AutoBitrate.gradualLoss(4, 4))  // 14:17: loss built up
		assertEquals(false, AutoBitrate.gradualLoss(1, 4)) // a cliff out of a clean stream
		assertEquals(true, AutoBitrate.gradualLoss(0, 1))  // too little to tell
	}

	@Test fun endOfStreamRules()
	{
		// v1.84: damage no longer steps down; a step per 2 minutes without a drop
		assertEquals(40 to "", AutoBitrate.afterStream(40, 40, 600.0, 60, 0))
		assertEquals(40, AutoBitrate.afterStream(20, 40, 600.0, 60, 0).first)
		assertEquals(20 to "", AutoBitrate.afterStream(20, 40, 30.0, 0, 0))
		assertEquals(20 to "", AutoBitrate.afterStream(20, 40, 600.0, 50, 1))
		assertEquals(25, AutoBitrate.afterStream(20, 40, 90.0, 0, 0).first)
		assertEquals(30, AutoBitrate.afterStream(20, 40, 300.0, 0, 0).first)
		assertEquals(25, AutoBitrate.afterStream(20, 25, 900.0, 0, 0).first)
	}
}
