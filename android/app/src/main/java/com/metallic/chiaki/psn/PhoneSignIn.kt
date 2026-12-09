// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.psn

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.util.Base64
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import java.io.ByteArrayOutputStream
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.ServerSocket
import java.net.Socket
import java.net.SocketTimeoutException
import java.net.URLDecoder
import java.security.SecureRandom

/**
 * PSRelay v1.89: PSN sign-in on the TV with a phone (UX plan phase 4).
 *
 * Sony's own TV app shows a QR code and you sign in on your phone. The PS Remote
 * Play sign-in that PSRelay (like chiaki-ng) uses only sends its one-time code to
 * Sony's own redirect page, so nothing can carry it back to the TV by itself.
 * Instead, while the sign-in page is open, the TV serves a small page on the home
 * network at a random one-time address. The phone opens Sony's sign-in from it,
 * and the user pastes the address Sony ends on into the same page. The TV then
 * exchanges the code itself, exactly as PsnSignInActivity does.
 *
 * Only on the local network, only while the page is open, nothing goes through a
 * server of ours. The password goes only to Sony.
 */
class PhoneSignIn(private val ctx: Context, private val onDone: (error: String?) -> Unit)
{
	@Volatile var state = "waiting" // waiting, opened, exchanging, done, error
		private set
	@Volatile var error = ""
		private set
	val url: String
	val qrDataUrl: String

	private val duid = PsnAuth.newDuid()
	private val token = ByteArray(9).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it) }
	private val server: ServerSocket
	@Volatile private var stopped = false

	init
	{
		val ip = lanAddress() ?: throw PsnAuth.PsnException("This TV isn't on a home network, so a phone can't reach it. Sign in on the TV instead.")
		server = ServerSocket(0, 8, ip)
		server.soTimeout = 1000
		url = "http://${ip.hostAddress}:${server.localPort}/$token"
		qrDataUrl = qr(url)
		Thread({ serve() }, "psn-phone-sign-in").apply { isDaemon = true }.start()
	}

	fun stop()
	{
		stopped = true
		try { server.close() } catch(e: Exception) {}
	}

	private fun serve()
	{
		val until = System.currentTimeMillis() + 15 * 60_000 // a forgotten page doesn't stay open
		while(!stopped && System.currentTimeMillis() < until)
		{
			val s = try { server.accept() } catch(e: SocketTimeoutException) { continue } catch(e: Exception) { break }
			try { s.soTimeout = 10_000; handle(s) } catch(e: Exception) {} finally { try { s.close() } catch(e: Exception) {} }
		}
		stop()
	}

	private fun handle(s: Socket)
	{
		val input = s.getInputStream().buffered()
		val head = StringBuilder()
		while(!head.endsWith("\r\n\r\n") && head.length < 8192)
		{
			val b = input.read()
			if(b < 0) return
			head.append(b.toChar())
		}
		val lines = head.split("\r\n")
		val (method, path) = lines[0].split(" ").let { (it.getOrNull(0) ?: "") to (it.getOrNull(1) ?: "") }
		val length = lines.firstOrNull { it.startsWith("content-length:", true) }?.substringAfter(':')?.trim()?.toIntOrNull() ?: 0
		if(path.substringBefore('?') != "/$token")
			return reply(s, 404, "<p>This sign-in link has expired. Open the QR code on the TV again.</p>")
		if(method == "GET")
		{
			if(state == "waiting") state = "opened"
			return reply(s, 200, page(""))
		}
		if(method != "POST" || length !in 1..16384)
			return reply(s, 400, page("That didn't work. Try again."))
		val body = ByteArray(length)
		var got = 0
		while(got < length) { val n = input.read(body, got, length - got); if(n < 0) break; got += n }
		val pasted = String(body, 0, got).split('&').firstOrNull { it.startsWith("link=") }
			?.substringAfter('=')?.let { URLDecoder.decode(it, "UTF-8") }?.trim() ?: ""
		val found = try { codeFrom(pasted) } catch(e: PsnAuth.PsnException) { return reply(s, 200, page(e.message ?: "")) }
		val code = found ?: return reply(s, 200, page("That isn't the address Sony's page ended on. It starts with ${PsnAuth.REDIRECT_URI} and has code= in it. Copy it from the address bar and paste it again."))
		if(state == "exchanging" || state == "done")
			return reply(s, 200, done())
		state = "exchanging"
		try
		{
			val account = PsnAuth.accountFromCode(code, duid)
			PsnStore.save(ctx, account)
			state = "done"
			reply(s, 200, done(account.onlineId))
			stopped = true
			onDone(null)
		}
		catch(e: PsnAuth.PsnException)
		{
			state = "opened"
			reply(s, 200, page("${e.message} Sign in again with step 1: each sign-in address works only once."))
		}
	}

	/** Postel: the full address, the address without its start, or just the code. */
	private fun codeFrom(text: String): String?
	{
		if(text.isEmpty()) return null
		val start = text.indexOf(PsnAuth.REDIRECT_URI)
		if(start >= 0) return PsnAuth.codeFromRedirect(text.substring(start).split(' ', '\n')[0])
		Regex("[?&]code=([A-Za-z0-9._~-]+)").find(text)?.let { return it.groupValues[1] }
		return if(Regex("[A-Za-z0-9]{4,12}").matches(text)) text else null
	}

	private fun reply(s: Socket, status: Int, html: String)
	{
		val body = html.toByteArray()
		val reason = mapOf(200 to "OK", 400 to "Bad Request", 404 to "Not Found")[status] ?: "OK"
		s.getOutputStream().apply {
			write(("HTTP/1.1 $status $reason\r\nContent-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n" +
				"Referrer-Policy: no-referrer\r\nContent-Length: ${body.size}\r\nConnection: close\r\n\r\n").toByteArray())
			write(body)
			flush()
		}
	}

	private fun esc(t: String) = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;")

	private val style = """<meta name="viewport" content="width=device-width,initial-scale=1"><style>
		body{font:16px/1.45 system-ui,sans-serif;background:#0b1020;color:#e8ecf6;margin:0;padding:22px;max-width:520px}
		h1{font-size:22px;margin:0 0 4px}.sub{color:#9aa6c2;margin:0 0 18px}
		ol{padding:0;margin:0;list-style:none;counter-reset:s}li{counter-increment:s;background:#151c33;border-radius:14px;padding:14px 14px 14px 54px;margin-bottom:12px;position:relative}
		li:before{content:counter(s);position:absolute;left:14px;top:13px;width:28px;height:28px;border-radius:50%;background:#2f6bff;display:grid;place-items:center;font-weight:700}
		a.btn,button{display:block;width:100%;box-sizing:border-box;text-align:center;background:#2f6bff;color:#fff;border:0;border-radius:12px;padding:13px;font:600 16px system-ui;text-decoration:none;margin-top:10px}
		textarea{width:100%;box-sizing:border-box;min-height:84px;border-radius:10px;border:1px solid #33406a;background:#0b1020;color:#e8ecf6;padding:10px;font:14px monospace;margin-top:8px}
		.err{background:#4a1d27;border-radius:12px;padding:12px;margin-bottom:14px}.ok{font-size:40px}.n{color:#9aa6c2;font-size:14px}</style>"""

	private fun page(err: String) = """<!doctype html><html><head><title>PSRelay sign-in</title>$style</head><body>
		<h1>Sign in to PSN for PSRelay</h1><p class="sub">Your TV finishes by itself after step 3.</p>
		${if(err.isNotEmpty()) "<div class=\"err\">${esc(err)}</div>" else ""}
		<ol><li><b>Sign in on Sony's page.</b> Your password goes only to Sony.<a class="btn" href="${esc(PsnAuth.authorizeUrl(duid))}" target="_blank" rel="noreferrer">Sign In with PlayStation</a></li>
		<li><b>Copy the address.</b> After you sign in, Sony's page may look empty. Tap the address bar and copy the whole address (it has <i>code=</i> in it).</li>
		<li><b>Come back to this page and paste it here.</b><form method="post"><textarea name="link" placeholder="${esc(PsnAuth.REDIRECT_URI)}?code=..." autocapitalize="off" autocomplete="off" spellcheck="false"></textarea><button type="submit">Finish on the TV</button></form></li></ol>
		<p class="n">This page works only on your home network and only while the sign-in page is open on the TV.</p></body></html>"""

	private fun done(name: String = "") = """<!doctype html><html><head><title>PSRelay sign-in</title>$style</head><body>
		<p class="ok">✓</p><h1>Signed in${if(name.isNotEmpty()) " as ${esc(name)}" else ""}</h1><p class="sub">Your TV carries on by itself. You can close this page.</p></body></html>"""

	companion object
	{
		/** The TV's IPv4 address on the home network (Wi-Fi or Ethernet). */
		fun lanAddress(): InetAddress? = try
		{
			NetworkInterface.getNetworkInterfaces().toList().filter { it.isUp && !it.isLoopback && !it.isVirtual }
				.sortedBy { if(it.name.startsWith("wlan") || it.name.startsWith("eth")) 0 else 1 }
				.flatMap { it.inetAddresses.toList() }.firstOrNull { it is Inet4Address && it.isSiteLocalAddress }
		}
		catch(e: Exception) { null }

		fun qr(text: String): String
		{
			val m = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, 0, 0, mapOf(EncodeHintType.MARGIN to 2))
			val scale = 8
			val bmp = Bitmap.createBitmap(m.width * scale, m.height * scale, Bitmap.Config.ARGB_8888)
			for(y in 0 until bmp.height) for(x in 0 until bmp.width)
				bmp.setPixel(x, y, if(m.get(x / scale, y / scale)) Color.BLACK else Color.WHITE)
			val out = ByteArrayOutputStream()
			bmp.compress(Bitmap.CompressFormat.PNG, 100, out)
			return "data:image/png;base64," + Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)
		}
	}
}
