// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The same cases as tests/test_step_down.py for the Windows engine. */
class SlowDrawsTest
{
	private val slow = 15.0 // a 60 fps frame is 16.7 ms: over 13.3 is slow
	private val fast = 5.0

	@Test fun offAfterThreeSecondsInARow()
	{
		val d = SlowDraws(60)
		repeat(180) { assertFalse(d.add(slow)) }
		assertTrue(d.add(slow))
	}

	@Test fun oneFastPictureStartsAgain()
	{
		val d = SlowDraws(60)
		repeat(150) { d.add(slow) }
		assertFalse(d.add(fast))
		repeat(180) { assertFalse(d.add(slow)) }
	}

	@Test fun thirtyFpsHasTwiceTheTime()
	{
		val d = SlowDraws(30)
		repeat(1000) { assertFalse(d.add(slow)) }
	}
}
