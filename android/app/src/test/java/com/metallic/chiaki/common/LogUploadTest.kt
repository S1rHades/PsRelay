package com.metallic.chiaki.common

import org.junit.Assert.*
import org.junit.Test
import java.text.SimpleDateFormat
import java.util.Locale

/** v1.87: the TV's stream logs upload, against Windows' logupload.py rules. */
class LogUploadTest
{
	@Test
	fun redactsLikeWindows()
	{
		val t = LogUpload.redact("refresh_token=abcdef123 for MyAccount42 me@example.com " + "a1".repeat(20) + " ok", listOf("MyAccount42"))
		assertFalse(t.contains("abcdef123"))
		assertFalse(t.contains("MyAccount42"))
		assertFalse(t.contains("me@example.com"))
		assertFalse(t.contains("a1".repeat(20)))
		assertTrue(t.contains("refresh_token=[removed]"))
		assertTrue(t.endsWith(" ok"))
	}

	@Test
	fun xorRoundTripsWithTheBuildScriptsKey()
	{
		assertEquals("PSRelay-logs", String(LogUpload.OBF))
		val tok = "github_pat_11ABCDEFG0123456789_abcdefghijklmnopqrstuvwxyz"
		assertEquals(tok, String(LogUpload.xor(LogUpload.xor(tok.toByteArray()))))
	}

	@Test
	fun pathMatchesWindows()
	{
		val ms = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).parse("2026-12-09 13:05:07")!!.time
		assertEquals("ab12cd34/2026-12-09/130507-androidtv-v1.87.txt", LogUpload.relPath("ab12cd34", ms, "1.87", false))
		assertTrue(LogUpload.relPath("ab12cd34", ms, "1.87", true).endsWith(".txt.gz"))
	}
}
