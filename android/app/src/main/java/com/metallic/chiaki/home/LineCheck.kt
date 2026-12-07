// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.os.SystemClock
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.SocketTimeoutException

/**
 * PSRelay v1.86, the same check as Windows (psrelay/core/linecheck.py): before
 * a reconnect, is this TV's own internet losing packets? Small DNS queries
 * (the root zone's name servers) to two public resolvers, ten a second for
 * 5 s; 5% or more unanswered means the line is losing packets, so the user is
 * told and the reconnect waits longer. A resolver that answers nothing at all
 * is left out; when neither answers, the check can't tell (null).
 */
object LineCheck
{
	const val PROBES = 50
	const val LOSS_PCT = 5.0
	private val SERVERS = listOf("1.1.1.1", "8.8.8.8")
	private const val INTERVAL_MS = 100L
	private const val REPLY_WAIT_MS = 1000L
	val WAITS_MS = longArrayOf(15000L, 30000L, 60000L)

	fun query(id: Int): ByteArray = byteArrayOf(
		(id shr 8).toByte(), id.toByte(), 0x01, 0x00, 0, 1, 0, 0, 0, 0, 0, 0, // header: recursion asked, 1 question
		0, 0, 2, 0, 1) // ". NS IN"

	/** Loss in percent over the servers that answered at all (null: none did). */
	fun verdict(sent: IntArray, got: IntArray): Double?
	{
		var n = 0
		var ok = 0
		for(i in sent.indices)
			if(got[i] > 0) { n += sent[i]; ok += minOf(got[i], sent[i]) }
		if(n == 0)
			return null
		return Math.round(1000.0 * (n - ok) / n) / 10.0
	}

	fun lossy(pct: Double?) = pct != null && pct >= LOSS_PCT

	fun message(pct: Double, waitMs: Long): String =
		"Your internet connection is losing packets (${if(pct % 1.0 == 0.0) pct.toInt().toString() else pct.toString()}% lost on the way to the internet, " +
			"not just to your PS5), so reconnecting now would likely fail. Checking again in ${waitMs / 1000}s"

	fun measure(): Double? = try
	{
		DatagramSocket().use { sock ->
			val addrs = SERVERS.map { InetAddress.getByName(it) }
			val sent = IntArray(addrs.size)
			val got = IntArray(addrs.size)
			val base = (Math.random() * (0x10000 - PROBES)).toInt()
			val answered = HashSet<Int>()
			val buf = ByteArray(2048)
			val start = SystemClock.elapsedRealtime()
			fun drain(until: Long)
			{
				while(true)
				{
					val left = until - SystemClock.elapsedRealtime()
					if(left <= 0)
						return
					sock.soTimeout = left.toInt().coerceAtLeast(1)
					val pkt = DatagramPacket(buf, buf.size)
					try { sock.receive(pkt) } catch(e: SocketTimeoutException) { return }
					if(pkt.length < 2)
						continue
					val id = ((buf[0].toInt() and 0xff) shl 8) or (buf[1].toInt() and 0xff)
					val i = id - base
					if(i in 0 until PROBES && answered.add(i))
						got[i % addrs.size]++
				}
			}
			for(i in 0 until PROBES)
			{
				val s = i % addrs.size
				try
				{
					val q = query(base + i)
					sock.send(DatagramPacket(q, q.size, addrs[s], 53))
					sent[s]++
				}
				catch(e: Exception) {}
				drain(start + (i + 1) * INTERVAL_MS)
			}
			drain(SystemClock.elapsedRealtime() + REPLY_WAIT_MS)
			verdict(sent, got)
		}
	}
	catch(e: Exception) { null }
}
