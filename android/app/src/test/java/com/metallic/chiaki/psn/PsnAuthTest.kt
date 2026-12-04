package com.metallic.chiaki.psn

import org.junit.Assert.*
import org.junit.Test

class PsnAuthTest
{
	@Test
	fun accountIdIsTheUserIdAsEightLittleEndianBytes()
	{
		// Same as psrelay/core/psn.py: struct.pack("<Q", 0x0102030405060708)
		assertArrayEquals(byteArrayOf(8, 7, 6, 5, 4, 3, 2, 1), PsnAuth.accountIdFromUserId(0x0102030405060708L))
		// User IDs past 2^63 can't come from Sony's decimal string here, but the high byte must survive.
		assertEquals(0x80.toByte(), PsnAuth.accountIdFromUserId(Long.MIN_VALUE)[7])
	}

	@Test
	fun codeComesFromTheRedirectOnly()
	{
		assertEquals("abc", PsnAuth.codeFromRedirect(PsnAuth.REDIRECT_URI + "?code=abc&cid=x"))
		assertNull(PsnAuth.codeFromRedirect("https://my.account.sony.com/signin?code=abc"))
		assertNull(PsnAuth.codeFromRedirect(null))
	}

	@Test(expected = PsnAuth.PsnException::class)
	fun anErrorRedirectIsReported()
	{
		PsnAuth.codeFromRedirect(PsnAuth.REDIRECT_URI + "?error=access_denied&error_description=Denied%20by%20user")
	}

	@Test
	fun authorizeUrlNamesTheRemotePlayClient()
	{
		val url = PsnAuth.authorizeUrl
		assertTrue(url.startsWith("https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/authorize?"))
		assertTrue(url.contains("client_id=" + PsnAuth.CLIENT_ID))
		assertTrue(url.contains("redirect_uri=https%3A%2F%2Fremoteplay.dl.playstation.net%2Fremoteplay%2Fredirect"))
	}
}
