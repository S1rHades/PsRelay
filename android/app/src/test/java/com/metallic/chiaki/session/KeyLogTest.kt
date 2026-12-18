// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.session

import org.junit.Assert.*
import org.junit.Test

class KeyLogTest
{
	@Test
	fun first_onlyOncePerDeviceKeyAndScan()
	{
		val log = KeyLog()
		assertTrue(log.first(7, 4, 0x13a))
		assertFalse(log.first(7, 4, 0x13a))
		assertTrue(log.first(7, 4, 0x13b)) // same key code, other scan code
		assertTrue(log.first(8, 4, 0x13a)) // other device (the remote)
	}

	@Test
	fun first_stopsAtMax()
	{
		val log = KeyLog(max = 2)
		assertTrue(log.first(1, 1, 1))
		assertTrue(log.first(1, 2, 2))
		assertFalse(log.first(1, 3, 3))
	}

	@Test
	fun line_saysWhereItCameFromAndWhatItDoes()
	{
		val l = KeyLog.line("KEYCODE_BACK", 4, 0x13a, "Wireless Controller", 0x054c, 0x0ce6, true, "opens the stream menu")
		assertEquals("button: KEYCODE_BACK (key 4, scan 0x13a) from controller \"Wireless Controller\" vendor=0x054c product=0x0ce6 -> opens the stream menu", l)
		assertTrue(KeyLog.line("KEYCODE_BACK", 4, 158, "remote", 0, 0, false, "x").contains("from remote"))
	}
}
