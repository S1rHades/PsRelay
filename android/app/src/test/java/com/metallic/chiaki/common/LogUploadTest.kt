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
	fun aCrashKeepsItsStackButNotItsRegisters()
	{
		val p = "12-23 17:00:00.000  2101  2101 F DEBUG   : "
		assertTrue(LogUpload.isRegisters(p + "    x0  0000000000000000  x1  6d79746f6b656e21  x2  0000000000000006  x3  0000007fd1a2b3c4"))
		assertTrue(LogUpload.isRegisters(p + "    lr  0000007a1b2c3d4e  sp  0000007fd1a2b3c0  pc  0000007a1b2c3d50  pst 0000000060000000"))
		assertTrue(LogUpload.isRegisters(p + "    rax 0000000000000000  rbx 0000000000000835"))
		assertTrue(LogUpload.isRegisters(p + "    r8  0000000000000000  r9  0000000000000000"))
		assertTrue(LogUpload.isRegisters(p + "    rip 0000007a1b2c3d50  rbp 0000000000000000"))
		assertFalse(LogUpload.isRegisters(p + "      #00 pc 000000000004e0b8  /data/app/lib/arm64/libchiaki-jni.so (chiaki_session_stop+24)"))
		assertFalse(LogUpload.isRegisters(p + "signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x0"))
	}

	@Test
	fun pathMatchesWindows()
	{
		val ms = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).parse("2026-12-09 13:05:07")!!.time
		assertEquals("ab12cd34/2026-12-09/130507-androidtv-v1.87.txt", LogUpload.relPath("ab12cd34", ms, "1.87", false))
		assertTrue(LogUpload.relPath("ab12cd34", ms, "1.87", true).endsWith(".txt.gz"))
	}

	@Test
	fun anonymizesLikeWindows()
	{
		val raw = "sends to 0.0.0.0:9296 from 192.168.1.20 via 41.100.2.3:5000 cgnat 100.70.1.2 ap aa:bb:cc:dd:ee:ff v6 2001:db8::1 at 12:34:56,123 Living Room PS5 (PS5-123) Player_One rtt_ms=92.1"
		val t = LogUpload.anonymize(raw, listOf("Player_One"), listOf("Living Room PS5", "PS5-123"))
		for(gone in listOf("192.168.1.20", "41.100.2.3", "100.70.1.2", "aa:bb:cc", "2001:db8", "Living Room", "PS5-123", "Player_One"))
			assertFalse(gone, t.contains(gone))
		for(kept in listOf("0.0.0.0:9296", "[lan-ip]", "[public-ip]:5000", "[cgnat-ip]", "[mac]", "[ipv6]", "12:34:56,123", "[console] ([console])", "rtt_ms=92.1"))
			assertTrue(kept, t.contains(kept))
	}
}
