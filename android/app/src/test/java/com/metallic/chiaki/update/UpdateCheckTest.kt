package com.metallic.chiaki.update

import org.junit.Assert.*
import org.junit.Test

class UpdateCheckTest
{
	private val assets = listOf(
		"PSRelay-v1.64-win64.zip" to "https://x/zip",
		"PSRelay-v1.64-androidtv.apk" to "https://x/apk",
		"PSRelay-v1.64-androidtv-debug.apk" to "https://x/debug")

	@Test
	fun versionsCompareNumerically()
	{
		assertTrue(UpdateCheck.isNewer("v1.64", "1.63"))
		assertTrue(UpdateCheck.isNewer("v1.100", "1.99"))
		assertFalse(UpdateCheck.isNewer("v1.63", "1.63"))
		assertFalse(UpdateCheck.isNewer("v1.62", "1.63"))
		assertFalse(UpdateCheck.isNewer("nightly", "1.63"))
	}

	@Test
	fun picksTheApkThatCanInstallOverThisBuild()
	{
		assertEquals("https://x/apk", UpdateCheck.pick("v1.64", false, assets, "", "1.63", debug = false)?.url)
		assertEquals("https://x/debug", UpdateCheck.pick("v1.64", false, assets, "", "1.63", debug = true)?.url)
		assertEquals("1.64", UpdateCheck.pick("v1.64", false, assets, "", "1.63", debug = false)?.version)
	}

	@Test
	fun nothingWhenNotNewerOrNoApkOrPrerelease()
	{
		assertNull(UpdateCheck.pick("v1.63", false, assets, "", "1.63", debug = false))
		assertNull(UpdateCheck.pick("v1.64", true, assets, "", "1.63", debug = false))
		assertNull(UpdateCheck.pick("v1.64", false, assets.take(1), "", "1.63", debug = false))
	}
}
