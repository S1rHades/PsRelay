// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The rule is the Windows engine's: tests/test_step_down.py. */
class SlowDrawsTest
{
	private val slow = 15.0 // a 60 fps frame is 16.7 ms: over 13.3 is slow
	private val fast = 5.0

	@Test fun offAfterThreeSecondsInARow()
	{
		val d = SlowDraws(60)
		repeat(180) { assertFalse(d.add(slow)) }
		assertTrue((1..30).any { d.add(slow) }) // the average needs a moment to rise
	}

	@Test fun oneQuickPictureInAHundredDoesntKeepFsrOn()
	{
		val d = SlowDraws(60)
		assertTrue((1..400).any { d.add(if(it % 100 == 0) 13.0 else 17.0) })
	}

	@Test fun aFastSpellStartsAgain()
	{
		val d = SlowDraws(60)
		repeat(150) { assertFalse(d.add(slow)) }
		repeat(30) { assertFalse(d.add(fast)) }
		repeat(180) { assertFalse(d.add(slow)) }
	}

	@Test fun thirtyFpsHasTwiceTheTime()
	{
		val d = SlowDraws(30)
		repeat(1000) { assertFalse(d.add(slow)) }
	}
}
