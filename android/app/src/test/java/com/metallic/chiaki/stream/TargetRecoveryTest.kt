// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** The auto refresh says "now" exactly when Windows' TargetRecoveryWatch does,
 *  on the timelines in tests/fixtures/target_recovery.txt (generated from it). */
class TargetRecoveryTest
{
	private fun fixture(): File
	{
		var dir: File? = File("").absoluteFile
		while(dir != null)
		{
			val f = File(dir, "tests/fixtures/target_recovery.txt")
			if(f.isFile)
				return f
			dir = dir.parentFile
		}
		throw AssertionError("tests/fixtures/target_recovery.txt not found")
	}

	@Test fun sameAsWindowsOnEveryTimeline()
	{
		var cases = 0
		var recovery: TargetRecovery? = null
		var name = ""
		val told = ArrayList<Int>()
		var i = 0
		for(line in fixture().readLines())
		{
			if(line.startsWith("#") || line.isBlank())
				continue
			if(line.startsWith("case "))
			{
				val parts = line.split(" ", limit = 3)
				recovery = TargetRecovery(parts[1].toInt())
				name = parts[2]
				told.clear()
				i = 0
				continue
			}
			if(line.startsWith("expect "))
			{
				val want = line.removePrefix("expect ").let { if(it == "-") emptyList() else it.split(",").map(String::toInt) }
				assertEquals(name, want, told.toList())
				cases++
				continue
			}
			val (t, m, s, r) = line.split(" ")
			if(recovery!!.feed(t.toInt(), m.toDouble(), s.toLong(), r.toDouble()))
				told.add(i)
			i++
		}
		assertTrue("no cases read", cases >= 5)
	}

	@Test fun refreshBudget()
	{
		assertEquals(0L, TargetRecovery.notBefore(emptyList()))
		assertEquals(1_000L + 600_000L, TargetRecovery.notBefore(listOf(1_000L)))
		assertEquals(Long.MAX_VALUE, TargetRecovery.notBefore(listOf(1L, 2L, 3L)))
	}
}
