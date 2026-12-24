// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.common

import android.app.ApplicationExitInfo
import android.content.Context
import android.system.OsConstants
import android.util.Log
import com.metallic.chiaki.BuildConfig
import com.metallic.chiaki.update.GithubRoute
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.security.SecureRandom
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.zip.GZIPOutputStream

/**
 * PSRelay v1.87: every stream's logs go to the private S1rHades/PsRelay-logs
 * repository by themselves, as on Windows (psrelay/core/logupload.py).
 *
 * When a stream ends (and only once the user agreed on the first-launch page),
 * its session log and this app's own log lines from the stream (logcat, this
 * process only) are bundled with how it ended, made anonymous (anonymize(), as
 * Windows: tokens, keys, account IDs and names, emails, long hex/base64,
 * console names, IP and MAC addresses), and queued in files/upload-queue. A background
 * thread sends the queue between streams, never while one runs, through
 * GitHub's other servers when the usual one doesn't answer (GithubRoute).
 * Failures stay queued and are retried (1 min doubling to 30 min, and at
 * every start). Repository path:
 *   <device id>/<YYYY-MM-DD>/<HHMMSS>-androidtv-v<version>.txt(.gz)
 * The token comes from the release build (assets/logs.key, written by
 * scripts/write_logs_key.py from the LOGS_UPLOAD_TOKEN secret).
 */
object LogUpload
{
	private const val TAG = "PSRelay"
	const val REPO = "S1rHades/PsRelay-logs"
	private const val API = "https://api.github.com/repos/$REPO/contents/"
	private const val QUEUE = "upload-queue"
	private const val MAX_FILES = 60
	private const val MAX_QUEUE_BYTES = 150L * 1024 * 1024
	const val GZIP_OVER = 256 * 1024
	private const val MAX_PART = 16L * 1024 * 1024
	private const val RETRY_FIRST_MS = 60_000L
	private const val RETRY_MAX_MS = 1_800_000L
	private const val START_DELAY_MS = 20_000L
	val OBF = "PSRelay-logs".toByteArray() // the same in logupload.py and write_logs_key.py

	/** Streams running now (StreamActivity counts itself in and out). */
	@Volatile var streams = 0
	@Volatile private var markMs = 0L
	private val lock = Object()
	private var thread: Thread? = null
	private var kicked = false
	private var retryMs = RETRY_FIRST_MS

	// ---- pure parts (unit tested) ---------------------------------------------
	fun xor(data: ByteArray) = ByteArray(data.size) { i -> (data[i].toInt() xor OBF[i % OBF.size].toInt()).toByte() }

	private val secretKeys = Regex("(?i)\\b(regist_key|morning|rp_key|psn_token|access_token|refresh_token|auth_token|psn_account_id|token|password|secret)\\b(\\s*[=:]\\s*)(\\S+)")
	private val hex = Regex("\\b[0-9a-fA-F]{32,}\\b")
	private val b64 = Regex("(?<![A-Za-z0-9+/])[A-Za-z0-9+/_-]{40,}={0,2}")
	private val email = Regex("[\\w.+-]+@[\\w-]+\\.[\\w.-]+")

	/** Windows' diagnostics.redact(), rule for rule. */
	fun redact(text: String, extra: List<String> = emptyList()): String
	{
		var t = text
		for(s in extra) if(s.length >= 4) t = t.replace(s, "[account]")
		t = secretKeys.replace(t) { "${it.groupValues[1]}${it.groupValues[2]}[removed]" }
		t = hex.replace(t, "[hex]")
		t = b64.replace(t, "[removed]")
		t = email.replace(t, "[email]")
		return t
	}

	private val mac = Regex("\\b[0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5}\\b")
	private val ipv6 = Regex("(?<![\\w:])(?:[0-9a-fA-F]{1,4}:){2,7}(?::|[0-9a-fA-F]{1,4})(?![\\w:])|(?<![\\w:])(?:[0-9a-fA-F]{1,4}:)*:(?::?[0-9a-fA-F]{1,4})+(?![\\w:])")
	private val ipv4 = Regex("(?<![\\d.])(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})(?![\\d.])")
	private val keepIps = setOf("0.0.0.0", "127.0.0.1", "255.255.255.255", "1.1.1.1", "8.8.8.8")

	private fun maskIpv4(m: MatchResult): String
	{
		val ip = m.value
		val (a, b, c, d) = m.groupValues.drop(1).map { it.toInt() }
		return when
		{
			maxOf(a, b, c, d) > 255 || ip in keepIps || a >= 224 -> ip
			a == 10 || (a == 172 && b in 16..31) || (a == 192 && b == 168) -> "[lan-ip]"
			a == 100 && b in 64..127 -> "[cgnat-ip]"
			a == 169 && b == 254 -> "[link-local-ip]"
			else -> "[public-ip]"
		}
	}

	/** Windows' logupload.anonymize(): redact(), then console names, IP and MAC addresses. */
	fun anonymize(text: String, account: List<String> = emptyList(), consoles: List<String> = emptyList()): String
	{
		var t = text
		for(n in consoles.filter { it.length >= 3 }.distinct().sortedByDescending { it.length }) t = t.replace(n, "[console]")
		t = redact(t, account)
		t = mac.replace(t, "[mac]")
		t = ipv6.replace(t) { m ->
			val v = m.value
			if(v.count { it == ':' } < 2 || v == "::1" || (v.all { it.isDigit() || it == ':' } && v.count { it == ':' } == 2)) v else "[ipv6]"
		}
		t = ipv4.replace(t) { maskIpv4(it) }
		return t
	}

	fun relPath(device: String, startMs: Long, version: String, gz: Boolean): String =
		"$device/${SimpleDateFormat("yyyy-MM-dd/HHmmss", Locale.US).format(Date(startMs))}-androidtv-v$version.txt" + (if(gz) ".gz" else "")

	// ---- the token and this TV's id ------------------------------------------------
	private fun token(ctx: Context): String = try
	{
		val blob = ctx.assets.open("logs.key").use { it.readBytes() }.toString(Charsets.US_ASCII).trim()
		if(blob.isEmpty()) "" else String(xor(android.util.Base64.decode(blob, android.util.Base64.DEFAULT)), Charsets.UTF_8)
	}
	catch(e: IOException) { "" }

	private fun deviceId(ctx: Context): String
	{
		val f = File(ctx.filesDir, "device-id.txt")
		try { f.readText().trim().takeIf { it.matches(Regex("[0-9a-f]{8}")) }?.let { return it } } catch(_: IOException) {}
		val v = ByteArray(4).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it) }
		try { f.writeText(v) } catch(_: IOException) {}
		return v
	}

	private fun queueDir(ctx: Context) = File(ctx.filesDir, QUEUE).also { it.mkdirs() }

	/** v1.92: stream log sharing turned off: drop what's still waiting. */
	fun clearQueue(ctx: Context) = synchronized(lock) { (queueDir(ctx).listFiles() ?: arrayOf()).count { it.isFile && it.delete() } }

	// ---- bundling ------------------------------------------------------------------
	private fun markFile(ctx: Context) = File(ctx.filesDir, "stream-mark")

	/** A stream is starting: what it writes from here is its own. v2.33: kept in
	 *  a file too. Still there when PSRelay starts, it died during that stream. */
	fun markStream(ctx: Context)
	{
		markMs = System.currentTimeMillis()
		try { markFile(ctx).writeText("$markMs") } catch(_: IOException) {}
	}

	/** The stream ended in the ordinary way, even if the home screen (in the background) hasn't been told yet. */
	fun streamEnded(ctx: Context) { markFile(ctx).delete() }

	private fun tail(f: File, max: Long): String
	{
		val size = f.length()
		if(size <= max) return f.readText()
		f.inputStream().use { s ->
			val head = ByteArray((max / 4).toInt())
			var n = 0
			while(n < head.size) { val r = s.read(head, n, head.size - n); if(r < 0) break; n += r }
			s.skip(size - max) // to the last 3/4 of max
			return String(head, 0, n) + "\n[... ${size - max} bytes skipped ...]\n" + String(s.readBytes())
		}
	}

	/** v2.33: the stream PSRelay died in (a crash in the app or in libchiaki takes
	 *  the whole app with it): when it started and how it ended. Null when none. Once. */
	fun takeDied(ctx: Context): Pair<Long, String>?
	{
		val f = markFile(ctx)
		if(markMs != 0L || !f.exists()) return null // running now, or ended normally
		val start = try { f.readText().trim().toLong() } catch(_: Exception) { 0L }
		f.delete()
		return if(start > 0) start to howItDied(ctx, start) else null
	}

	private fun howItDied(ctx: Context, since: Long): String
	{
		if(android.os.Build.VERSION.SDK_INT < 30) return "unknown (Android ${android.os.Build.VERSION.RELEASE})"
		val x = (ctx.getSystemService(Context.ACTIVITY_SERVICE) as android.app.ActivityManager)
			.getHistoricalProcessExitReasons(null, 0, 0)
			// Not the web page's own process, which Android ends right after ours.
			.firstOrNull { it.timestamp >= since && it.processName == ctx.packageName } ?: return "unknown"
		// Android sometimes records only the signal that ended us, before its crash report is in (seen in CI).
		val crashed = x.reason == ApplicationExitInfo.REASON_SIGNALED && x.status in setOf(OsConstants.SIGILL, OsConstants.SIGABRT, OsConstants.SIGFPE, OsConstants.SIGSEGV, OsConstants.SIGBUS)
		val why = if(crashed) "native crash" else when(x.reason)
		{
			ApplicationExitInfo.REASON_CRASH_NATIVE -> "native crash"
			ApplicationExitInfo.REASON_CRASH -> "app crash"
			ApplicationExitInfo.REASON_ANR -> "not responding"
			ApplicationExitInfo.REASON_LOW_MEMORY -> "Android needed the memory"
			else -> "reason ${x.reason}"
		}
		return "$why, status ${x.status}, ${x.description.orEmpty()}"
	}

	// A crash's processor registers in logcat: they can hold bytes of a key.
	private val registers = Regex("\\bDEBUG\\s*:\\s+[a-z]\\w{1,3}\\s+[0-9a-f]{8}")
	fun isRegisters(line: String) = registers.containsMatchIn(line)

	/** died: from an earlier run of PSRelay, so under another process id (an app only sees its own lines). */
	private fun logcat(sinceMs: Long, died: Boolean): String = try
	{
		val since = SimpleDateFormat("MM-dd HH:mm:ss.SSS", Locale.US).format(Date(sinceMs - 2000))
		val p = ProcessBuilder("logcat", "-d", "-v", "threadtime", "-T", since, *(if(died) arrayOf() else arrayOf("--pid=${android.os.Process.myPid()}")))
			.redirectErrorStream(true).start()
		val out = p.inputStream.bufferedReader().use { r ->
			val sb = StringBuilder()
			r.lineSequence().forEach { if(sb.length < MAX_PART && !isRegisters(it)) sb.append(it).append('\n') }
			sb.toString()
		}
		p.waitFor()
		out
	}
	catch(e: Exception) { "(couldn't read: $e)" }

	/** After a stream: bundle its logs and queue them. Never throws; call off the main thread. */
	/** The stream that just ended: when it started (0: not marked), now cleared. Main thread. */
	fun takeMark(ctx: Context): Long = markMs.also { markMs = 0; streamEnded(ctx) }

	fun queueStream(ctx: Context, start: Long, end: Long, summary: String, logs: LogManager, consoles: List<String> = emptyList(), died: Boolean = false)
	{
		if(start <= 0) return
		try
		{
			val sb = StringBuilder()
			sb.append("PSRelay stream logs: v${BuildConfig.VERSION_NAME} on androidtv (${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL}, Android ${android.os.Build.VERSION.RELEASE}), device ${deviceId(ctx)}\n")
			sb.append("Stream started ${SimpleDateFormat("yyyy-MM-dd HH:mm:ss Z", Locale.US).format(Date(start))}\n\n")
			sb.append("== Summary ==\n").append(summary).append('\n')
			for(f in logs.files.filter { it.date.time >= start - 2000 && it.date.time <= end }.sortedBy { it.date })
				sb.append("\n== ${f.filename} (session log) ==\n").append(tail(f.file, MAX_PART)).append('\n')
			sb.append("\n== logcat (this app, from the stream's start) ==\n").append(logcat(start, died))
			val acc = com.metallic.chiaki.psn.PsnStore.load(ctx)
			val secrets = if(acc == null) emptyList() else listOf(acc.onlineId, acc.userId.toString(), acc.accountIdBase64, acc.duid)
			var data = anonymize(sb.toString(), secrets, consoles).toByteArray()
			val gz = data.size > GZIP_OVER
			if(gz) data = java.io.ByteArrayOutputStream().also { o -> GZIPOutputStream(o).use { it.write(data) } }.toByteArray()
			val rel = relPath(deviceId(ctx), start, BuildConfig.VERSION_NAME, gz)
			val q = queueDir(ctx)
			val tmp = File(q, rel.replace("/", "__") + ".part")
			tmp.writeBytes(data)
			tmp.renameTo(File(q, rel.replace("/", "__")))
			trim(q)
			Log.i(TAG, "Stream logs queued for upload: $rel")
		}
		catch(e: Exception) { Log.w(TAG, "Couldn't queue the stream's logs: $e") }
		kick(ctx)
	}

	private fun pending(q: File) = (q.listFiles() ?: arrayOf()).filter { it.isFile && !it.name.endsWith(".part") }.sortedBy { it.name }

	private fun trim(q: File)
	{
		val files = pending(q).toMutableList()
		var total = files.sumOf { it.length() }
		while(files.isNotEmpty() && (files.size > MAX_FILES || total > MAX_QUEUE_BYTES))
		{
			val f = files.removeAt(0)
			total -= f.length()
			f.delete()
		}
	}

	// ---- sending -------------------------------------------------------------------
	private class Refused(msg: String): IOException(msg)

	private fun put(rel: String, data: ByteArray, tok: String)
	{
		val url = URL(API + rel.split('/').joinToString("/") { URLEncoder.encode(it, "UTF-8").replace("+", "%20") })
		val body = "{\"message\":\"logs: $rel\",\"content\":\"${android.util.Base64.encodeToString(data, android.util.Base64.NO_WRAP)}\"}".toByteArray()
		val headers = mapOf("Accept" to "application/vnd.github+json", "User-Agent" to "PSRelay-Logs/${BuildConfig.VERSION_NAME}",
			"X-GitHub-Api-Version" to "2022-11-28", "Authorization" to "Bearer $tok", "Content-Type" to "application/json")
		val conn = url.openConnection() as HttpURLConnection
		val code = try
		{
			conn.connectTimeout = GithubRoute.FIRST_TRY_MS
			conn.readTimeout = 60000
			conn.requestMethod = "PUT"
			conn.doOutput = true
			headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
			conn.setFixedLengthStreamingMode(body.size)
			try { conn.connect() }
			catch(e: IOException)
			{
				Log.w(TAG, "api.github.com didn't answer ($e): sending logs through GitHub's other servers")
				return check(GithubRoute.send(url, "PUT", headers, body).code)
			}
			conn.outputStream.use { it.write(body) }
			conn.responseCode
		}
		finally { conn.disconnect() }
		check(code)
	}

	private fun check(code: Int)
	{
		when
		{
			code in 200..299 || code == 422 -> return // 422: already there (an earlier try got through)
			code == 401 || code == 403 || code == 404 -> throw Refused("GitHub refused the logs token ($code)")
			else -> throw IOException("GitHub answered $code")
		}
	}

	/** Send what's queued, oldest first: "idle", "busy", "no-token", "failed" or "refused". */
	private fun runOnce(ctx: Context): String
	{
		val files = pending(queueDir(ctx))
		if(files.isEmpty()) return "idle"
		val tok = token(ctx)
		if(tok.isEmpty()) return "no-token"
		for(f in files)
		{
			if(streams > 0) return "busy"
			try { put(f.name.replace("__", "/"), f.readBytes(), tok) }
			catch(e: Refused) { Log.w(TAG, "Stream logs upload: ${e.message}"); return "refused" }
			catch(e: IOException) { Log.w(TAG, "Stream logs upload: $e (${files.size} waiting)"); return "failed" }
			f.delete()
			Log.i(TAG, "Stream logs uploaded: ${f.name.replace("__", "/")}")
		}
		return "idle"
	}

	fun kick(ctx: Context)
	{
		synchronized(lock)
		{
			retryMs = RETRY_FIRST_MS
			kicked = true
			lock.notifyAll()
		}
		start(ctx, 0)
	}

	/** The background sender (once per process). */
	fun start(ctx: Context, delayMs: Long = START_DELAY_MS)
	{
		val app = ctx.applicationContext
		synchronized(lock)
		{
			if(thread != null) return
			thread = Thread({
				synchronized(lock) { if(!kicked) lock.wait(delayMs.coerceAtLeast(1)) }
				while(true)
				{
					synchronized(lock) { kicked = false }
					while(streams > 0) Thread.sleep(5000)
					val state = try { runOnce(app) } catch(e: Exception) { "failed" }
					if(state == "busy") continue
					synchronized(lock)
					{
						val wait = when(state) { "idle" -> 0L; "failed" -> retryMs; else -> RETRY_MAX_MS }
						if(state == "failed") retryMs = (retryMs * 2).coerceAtMost(RETRY_MAX_MS)
						if(state == "idle") retryMs = RETRY_FIRST_MS
						if(!kicked) lock.wait(wait) // 0: until kicked
					}
				}
			}, "psrelay-logs").also { it.isDaemon = true; it.priority = Thread.MIN_PRIORITY; it.start() }
		}
	}
}
