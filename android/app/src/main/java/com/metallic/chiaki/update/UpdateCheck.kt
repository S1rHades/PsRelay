// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.update

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.util.Log
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.lifecycle.lifecycleScope
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.metallic.chiaki.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * PSRelay: updates from GitHub releases, as the Windows app does
 * (psrelay/core/updater.py): the latest release's Android TV APK, if newer.
 */
object UpdateCheck
{
	const val REPO = "S1rHades/PsRelay"
	private const val API = "https://api.github.com/repos/$REPO/releases/latest"

	/** A signed APK only updates a signed one, a debug APK only a debug one. */
	fun assetRegex(debug: Boolean) =
		if(debug) Regex("""^PSRelay-v\d+\.\d+-androidtv-debug\.apk$""", RegexOption.IGNORE_CASE)
		else Regex("""^PSRelay-v\d+\.\d+-androidtv\.apk$""", RegexOption.IGNORE_CASE)

	fun parseVersion(text: String?): List<Int>?
	{
		val m = Regex("""v?(\d+(?:\.\d+)*)""").matchEntire(text?.trim() ?: return null) ?: return null
		return m.groupValues[1].split('.').map { it.toInt() }
	}

	fun isNewer(latest: String?, current: String?): Boolean
	{
		val a = parseVersion(latest) ?: return false
		val b = parseVersion(current) ?: return false
		for(i in 0 until maxOf(a.size, b.size))
		{
			val x = a.getOrElse(i) { 0 }
			val y = b.getOrElse(i) { 0 }
			if(x != y) return x > y
		}
		return false
	}

	data class Update(val version: String, val assetName: String, val url: String, val notes: String)

	/** Pick the update out of `releases/latest`'s answer; null when there's nothing newer for this build. */
	fun pick(tag: String?, draftOrPre: Boolean, assets: List<Pair<String, String>>, notes: String, current: String, debug: Boolean): Update?
	{
		if(draftOrPre || !isNewer(tag, current))
			return null
		val re = assetRegex(debug)
		val (name, url) = assets.firstOrNull { re.matches(it.first) } ?: return null
		return Update(tag!!.trimStart('v'), name, url, notes)
	}

	private val userAgent get() = "PSRelay-Updater/${BuildConfig.VERSION_NAME}"

	/** releases/latest's answer: status and body. v1.80: through GitHub's other servers when the usual one doesn't answer (GithubRoute). */
	private fun fetchLatest(): Pair<Int, String>
	{
		val headers = mapOf("Accept" to "application/vnd.github+json", "User-Agent" to userAgent)
		val conn = URL(API).openConnection() as HttpURLConnection
		try
		{
			conn.connectTimeout = GithubRoute.FIRST_TRY_MS
			conn.readTimeout = 10000
			headers.forEach { (k, v) -> conn.setRequestProperty(k, v) }
			try { conn.connect() }
			catch(e: IOException)
			{
				Log.w("PSRelay", "api.github.com didn't answer ($e): trying GitHub's other servers")
				val r = GithubRoute.get(URL(API), headers)
				return r.code to String(r.body, Charsets.UTF_8)
			}
			if(conn.responseCode != 200)
				return conn.responseCode to ""
			return 200 to conn.inputStream.bufferedReader().use { it.readText() }
		}
		finally
		{
			conn.disconnect()
		}
	}

	/** A download's connection. v1.80: github.com's redirect through GitHub's other servers when the usual one doesn't answer. */
	private fun openDownload(url: String): HttpURLConnection
	{
		val conn = URL(url).openConnection() as HttpURLConnection
		conn.instanceFollowRedirects = true
		conn.connectTimeout = GithubRoute.FIRST_TRY_MS
		conn.readTimeout = 30000
		conn.setRequestProperty("User-Agent", userAgent)
		try
		{
			conn.connect()
			return conn
		}
		catch(e: IOException)
		{
			conn.disconnect()
			val u = URL(url)
			if(!GithubRoute.covers(u))
				throw e
			Log.w("PSRelay", "${u.host} didn't answer ($e): asking GitHub's other servers for the download")
			val r = GithubRoute.get(u, mapOf("User-Agent" to userAgent), headOnly = true)
			val location = r.header("location") ?: throw IOException("GitHub didn't send the download's address (HTTP ${r.code})")
			val next = URL(u, location).openConnection() as HttpURLConnection
			next.instanceFollowRedirects = true
			next.connectTimeout = 15000
			next.readTimeout = 30000
			next.setRequestProperty("User-Agent", userAgent)
			return next
		}
	}

	fun latest(): Update?
	{
		val (code, text) = fetchLatest()
		if(code != 200)
			return null
		val data = JSONObject(text)
		val arr = data.optJSONArray("assets")
		val assets = (0 until (arr?.length() ?: 0)).map {
			val a = arr!!.getJSONObject(it)
			a.optString("name") to a.optString("browser_download_url")
		}
		return pick(data.optString("tag_name"), data.optBoolean("draft") || data.optBoolean("prerelease"),
				assets, data.optString("body"), BuildConfig.VERSION_NAME, BuildConfig.DEBUG)
	}

	/** Once per app start, quietly: offline or rate-limited just means no prompt. */
	fun checkOnStart(activity: AppCompatActivity)
	{
		activity.lifecycleScope.launch {
			val update = try { withContext(Dispatchers.IO) { latest() } }
				catch(e: Exception) { Log.i("PSRelay", "update check failed: $e"); null }
				?: return@launch
			if(activity.isFinishing)
				return@launch
			MaterialAlertDialogBuilder(activity)
				.setTitle("PSRelay ${update.version} is out")
				.setMessage("You have ${BuildConfig.VERSION_NAME}. Download and install the update now?")
				.setPositiveButton("Update") { _, _ -> download(activity, update) }
				.setNegativeButton("Later", null)
				.show()
		}
	}

	private fun download(activity: AppCompatActivity, update: Update)
	{
		Toast.makeText(activity, "Downloading PSRelay ${update.version}…", Toast.LENGTH_LONG).show()
		activity.lifecycleScope.launch {
			val file = try
			{
				withContext(Dispatchers.IO) {
					val dir = File(activity.cacheDir, "updates").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
					val out = File(dir, update.assetName)
					val conn = openDownload(update.url)
					try { conn.inputStream.use { input -> out.outputStream().use { input.copyTo(it) } } }
					finally { conn.disconnect() }
					out
				}
			}
			catch(e: Exception)
			{
				Toast.makeText(activity, "The download failed ($e). Try again later.", Toast.LENGTH_LONG).show()
				return@launch
			}
			install(activity, file)
		}
	}

	fun install(activity: Activity, file: File)
	{
		// Android asks once for permission to install apps from PSRelay.
		if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls())
		{
			Toast.makeText(activity, "Allow PSRelay to install apps, then choose Update again.", Toast.LENGTH_LONG).show()
			activity.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${activity.packageName}")))
			return
		}
		val uri = FileProvider.getUriForFile(activity, BuildConfig.APPLICATION_ID + ".fileprovider", file)
		activity.startActivity(Intent(Intent.ACTION_VIEW).apply {
			setDataAndType(uri, "application/vnd.android.package-archive")
			addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
		})
	}

	/** PSRelay home screen: download with progress (0..1), blocking. */
	fun downloadBlocking(context: android.content.Context, update: Update, progress: (Double) -> Unit): File
	{
		val dir = File(context.cacheDir, "updates").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
		val out = File(dir, update.assetName)
		val conn = openDownload(update.url)
		try
		{
			val total = conn.contentLengthLong
			conn.inputStream.use { input -> out.outputStream().use { output ->
				val buf = ByteArray(64 * 1024)
				var done = 0L
				var last = 0L
				while(true)
				{
					val n = input.read(buf)
					if(n < 0) break
					output.write(buf, 0, n)
					done += n
					if(total > 0 && done - last > total / 50) { last = done; progress(done.toDouble() / total) }
				}
			} }
		}
		finally { conn.disconnect() }
		return out
	}
}
