package com.metallic.chiaki.update

import org.junit.Assert.*
import org.junit.Test
import java.io.ByteArrayInputStream
import java.net.URL

class GithubRouteTest
{
	private fun parse(raw: String, headOnly: Boolean = false) = GithubRoute.parse(ByteArrayInputStream(raw.toByteArray(Charsets.ISO_8859_1)), headOnly)

	@Test
	fun readsAChunkedAnswer()
	{
		val r = parse("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n5\r\n{\"a\":\r\n3;x=y\r\n 1}\r\n0\r\n\r\n")
		assertEquals(200, r.code)
		assertEquals("application/json", r.header("Content-Type"))
		assertEquals("{\"a\": 1}", String(r.body))
	}

	@Test
	fun readsALengthOrToTheEnd()
	{
		assertEquals("abc", String(parse("HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nabcdef").body))
		assertEquals("abcdef", String(parse("HTTP/1.1 200 OK\r\n\r\nabcdef").body))
	}

	@Test
	fun aRedirectNeedsOnlyItsHeaders()
	{
		val r = parse("HTTP/1.1 302 Found\r\nLocation: https://objects.githubusercontent.com/x\r\nContent-Length: 999\r\n\r\n", headOnly = true)
		assertEquals(302, r.code)
		assertEquals("https://objects.githubusercontent.com/x", r.header("location"))
	}

	@Test
	fun onlyGithubsBlockableHostsAreRerouted()
	{
		assertTrue(GithubRoute.covers(URL("https://api.github.com/repos/S1rHades/PsRelay/releases/latest")))
		assertTrue(GithubRoute.covers(URL("https://github.com/S1rHades/PsRelay/releases/download/v1.80/a.apk")))
		assertFalse(GithubRoute.covers(URL("https://objects.githubusercontent.com/x")))
		assertFalse(GithubRoute.covers(URL("http://api.github.com/")))
	}
}
