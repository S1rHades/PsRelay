// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.update

import android.util.Log
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.InputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SNIHostName
import javax.net.ssl.SSLPeerUnverifiedException
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory

/**
 * PSRelay v1.80: Windows' v1.75 updater fallback (psrelay/core/updater.py,
 * connect_github), on the TV.
 *
 * Some internet providers silently drop connections to the GitHub servers
 * DNS hands out for api.github.com and github.com (Algérie Télécom drops
 * 140.82.121.x), while GitHub's other front ends and its download hosts
 * connect fine. When the usual address doesn't answer, the request goes to
 * one of GitHub's other front ends instead. TLS still uses the real host
 * name (SNI), and the certificate is checked for it exactly as HttpsURLConnection
 * would, so nothing about trust changes.
 */
object GithubRoute
{
	private const val TAG = "PSRelay"
	/** The same lists as Windows (FALLBACK_IPS), in the order that answered from the blocked laptop. */
	val FALLBACK_IPS = mapOf(
		"api.github.com" to listOf("140.82.112.5", "140.82.114.5", "140.82.113.5", "140.82.112.6", "140.82.114.6", "140.82.113.6", "140.82.116.5", "140.82.116.6"),
		"github.com" to listOf("140.82.112.3", "140.82.112.4", "140.82.116.4", "140.82.114.3", "140.82.114.4", "140.82.113.3", "140.82.113.4", "140.82.116.3"))
	const val FIRST_TRY_MS = 6000 // the usual address, as on Windows
	private const val FALLBACK_TRY_MS = 3000
	private const val READ_MS = 15000
	private val working = HashMap<String, String>() // host -> the front end that answered this run

	class Response(val code: Int, val headers: Map<String, String>, val body: ByteArray)
	{
		fun header(name: String) = headers[name.lowercase()]
	}

	fun covers(url: URL) = url.protocol == "https" && url.host in FALLBACK_IPS

	/** GET url through GitHub's other front ends (the usual one didn't answer). Body read whole unless [headOnly]. */
	fun get(url: URL, requestHeaders: Map<String, String>, headOnly: Boolean = false): Response =
		send(url, "GET", requestHeaders, null, headOnly)

	/** v1.87: any request (the logs upload PUTs), with an optional body. */
	fun send(url: URL, method: String, requestHeaders: Map<String, String>, body: ByteArray?, headOnly: Boolean = false): Response
	{
		val host = url.host
		val known = synchronized(working) { working[host] }
		val ips = (listOfNotNull(known) + FALLBACK_IPS.getValue(host)).distinct()
		var last: IOException = IOException("no GitHub server answered for $host")
		for(ip in ips)
		{
			val socket = try { open(host, ip) } catch(e: IOException) { last = e; continue }
			socket.use { s ->
				synchronized(working) { working[host] = ip }
				Log.w(TAG, "$host didn't answer; reached it through GitHub's server $ip")
				val path = (url.path.ifEmpty { "/" }) + (url.query?.let { "?$it" } ?: "")
				val req = StringBuilder("$method $path HTTP/1.1\r\nHost: $host\r\nConnection: close\r\n")
				requestHeaders.forEach { (k, v) -> req.append("$k: $v\r\n") }
				if(body != null) req.append("Content-Length: ${body.size}\r\n")
				req.append("\r\n")
				s.outputStream.apply { write(req.toString().toByteArray(Charsets.US_ASCII)); body?.let { write(it) }; flush() }
				return parse(s.inputStream, headOnly)
			}
		}
		throw last
	}

	private fun open(host: String, ip: String): SSLSocket
	{
		val plain = Socket()
		try
		{
			plain.connect(InetSocketAddress(java.net.InetAddress.getByName(ip), 443), FALLBACK_TRY_MS)
			plain.soTimeout = READ_MS
			val ssl = (SSLSocketFactory.getDefault() as SSLSocketFactory).createSocket(plain, host, 443, true) as SSLSocket
			ssl.sslParameters = ssl.sslParameters.apply {
				serverNames = listOf(SNIHostName(host))
				endpointIdentificationAlgorithm = "HTTPS"
			}
			ssl.startHandshake()
			if(!HttpsURLConnection.getDefaultHostnameVerifier().verify(host, ssl.session))
			{
				ssl.close()
				throw SSLPeerUnverifiedException("$ip's certificate isn't for $host")
			}
			return ssl
		}
		catch(e: IOException)
		{
			try { plain.close() } catch(_: IOException) {}
			throw e
		}
	}

	/** An HTTP/1.1 response: status, headers (lower-case names), body (chunked or not). */
	fun parse(input: InputStream, headOnly: Boolean = false): Response
	{
		val head = ByteArrayOutputStream()
		var state = 0 // matches of \r\n\r\n
		while(state < 4)
		{
			val b = input.read()
			if(b < 0) throw IOException("GitHub closed the connection before its answer")
			head.write(b)
			state = when
			{
				(state == 0 || state == 2) && b == '\r'.code -> state + 1
				(state == 1 || state == 3) && b == '\n'.code -> state + 1
				b == '\r'.code -> 1
				else -> 0
			}
			if(head.size() > 64 * 1024) throw IOException("GitHub's answer has too long a header")
		}
		val lines = head.toString(Charsets.ISO_8859_1.name()).split("\r\n").filter { it.isNotEmpty() }
		val code = lines.firstOrNull()?.split(' ')?.getOrNull(1)?.toIntOrNull() ?: throw IOException("GitHub's answer isn't HTTP: ${lines.firstOrNull()}")
		val headers = lines.drop(1).mapNotNull { l -> l.indexOf(':').takeIf { it > 0 }?.let { l.substring(0, it).trim().lowercase() to l.substring(it + 1).trim() } }.toMap()
		if(headOnly)
			return Response(code, headers, ByteArray(0))
		val body = ByteArrayOutputStream()
		if(headers["transfer-encoding"]?.contains("chunked", true) == true)
		{
			while(true)
			{
				val size = readLine(input).substringBefore(';').trim().toInt(16)
				if(size == 0) break
				val buf = ByteArray(size)
				var off = 0
				while(off < size)
				{
					val n = input.read(buf, off, size - off)
					if(n < 0) throw IOException("GitHub's answer ended early")
					off += n
				}
				body.write(buf)
				readLine(input) // the chunk's CRLF
			}
		}
		else
		{
			val length = headers["content-length"]?.toLongOrNull()
			val buf = ByteArray(16 * 1024)
			var total = 0L
			while(length == null || total < length)
			{
				val n = input.read(buf, 0, if(length == null) buf.size else minOf(buf.size.toLong(), length - total).toInt())
				if(n < 0) break
				body.write(buf, 0, n)
				total += n
			}
		}
		return Response(code, headers, body.toByteArray())
	}

	private fun readLine(input: InputStream): String
	{
		val sb = StringBuilder()
		while(true)
		{
			val b = input.read()
			if(b < 0 || b == '\n'.code) break
			if(b != '\r'.code) sb.append(b.toChar())
		}
		return sb.toString()
	}
}
