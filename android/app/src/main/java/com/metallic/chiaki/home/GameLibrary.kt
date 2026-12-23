// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.content.Context
import android.util.Base64
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * PSRelay v2.3: the home screen's game row, a port of psrelay/core/library.py.
 *
 * The list is PSN's trophy list for the signed-in account (most recently
 * active first, with art and trophy progress): PSRelay's Remote Play sign-in
 * may read it, while Sony refuses it the play-history list. Without PSN: the
 * games PSRelay saw running on each console (discovery's running app).
 * Cached in the app's files, so the row draws at once; never fetched while
 * streaming (PsrApi only calls it from the home screen).
 */
class GameLibrary(context: Context)
{
	companion object
	{
		private const val TAG = "PSRelay"
		private const val API = "https://m.np.playstation.com/api"
		const val ROW_GAMES = 8
		private const val STALE_MS = 15 * 60 * 1000L
		private const val ART_MAX_BYTES = 50L * 1024 * 1024

		fun norm(name: String?): String = (name ?: "").lowercase().replace("™", "").replace("®", "").replace(Regex("[^a-z0-9]+"), "")

		/** PSN's trophy list, as the row needs it: PS5 and PS4 games, newest first. */
		fun parseTitles(data: JSONObject): List<JSONObject>
		{
			val out = mutableListOf<JSONObject>()
			val arr = data.optJSONArray("trophyTitles") ?: return out
			for(i in 0 until arr.length())
			{
				val t = arr.optJSONObject(i) ?: continue
				val id = t.optString("npCommunicationId"); val name = t.optString("trophyTitleName")
				if(id.isEmpty() || name.isEmpty() || t.optBoolean("hiddenFlag"))
					continue
				val plats = t.optString("trophyTitlePlatform").split(",").map { it.trim() }
				val plat = if("PS5" in plats) "PS5" else if("PS4" in plats) "PS4" else continue
				val earned = t.optJSONObject("earnedTrophies")
				var n = 0
				earned?.keys()?.forEach { k -> n += earned.optInt(k) }
				out.add(JSONObject().put("id", id).put("name", name).put("platform", plat)
					.put("svc", t.optString("npServiceName", if(plat == "PS5") "trophy2" else "trophy"))
					.put("progress", t.optInt("progress")).put("earned", n)
					.put("last_played", t.optString("lastUpdatedDateTime")).put("icon_url", t.optString("trophyTitleIconUrl")))
			}
			return out.sortedByDescending { it.optString("last_played") }
		}
	}

	class ScopeException(message: String): Exception(message)

	private val root = File(context.filesDir, "library").apply { mkdirs() }
	private val artDir = File(root, "art").apply { mkdirs() }
	private val lock = Any()
	@Volatile private var busy = false
	private var data: JSONObject = load("games.json") ?: JSONObject().put("games", JSONArray()).put("updated", 0L)
	private val seen: JSONObject = load("seen.json") ?: JSONObject()
	private val prefs: JSONObject = load("prefs.json") ?: JSONObject()

	private fun load(name: String): JSONObject? = try { JSONObject(File(root, name).readText()) } catch(e: Exception) { null }
	private fun save(name: String, v: JSONObject) = try { File(root, name).writeText(v.toString()) } catch(e: Exception) { Log.w(TAG, "games: couldn't save $name: $e") }
	private fun list(key: String): MutableList<String> = prefs.optJSONArray(key)?.let { a -> (0 until a.length()).map { a.getString(it) }.toMutableList() } ?: mutableListOf()
	private fun putList(key: String, v: List<String>) { prefs.put(key, JSONArray(v)); save("prefs.json", prefs) }

	private fun games(): List<JSONObject> = data.optJSONArray("games")?.let { a -> (0 until a.length()).map { a.getJSONObject(it) } } ?: listOf()

	fun stale() = System.currentTimeMillis() - data.optLong("updated") > STALE_MS

	fun noteRunning(console: String, titleId: String?, name: String?)
	{
		if(console.isEmpty() || titleId.isNullOrEmpty() || name.isNullOrEmpty())
			return
		synchronized(lock) {
			val c = seen.optJSONObject(console) ?: JSONObject().also { seen.put(console, it) }
			c.put(titleId, JSONObject().put("name", name).put("last_seen", System.currentTimeMillis() / 1000))
			save("seen.json", seen)
		}
	}

	/** A renamed console keeps the games seen running on it. */
	fun rename(old: String, new: String)
	{
		synchronized(lock) {
			val c = seen.optJSONObject(old) ?: return
			if(old == new) return
			seen.remove(old); seen.put(new, c)
			save("seen.json", seen)
		}
	}

	fun pin(id: String) { synchronized(lock) { putList("pinned", listOf(id) + list("pinned").filter { it != id }); putList("hidden", list("hidden").filter { it != id }) } }
	fun hide(id: String) { synchronized(lock) { putList("hidden", list("hidden").filter { it != id } + id); putList("pinned", list("pinned").filter { it != id }) } }
	fun unhideAll() { synchronized(lock) { putList("hidden", listOf()) } }

	private fun get(url: String, token: String): JSONObject
	{
		val c = URL(url).openConnection() as HttpURLConnection
		c.connectTimeout = 10000; c.readTimeout = 10000
		c.setRequestProperty("Authorization", "Bearer $token")
		c.setRequestProperty("User-Agent", "PSRelay")
		c.setRequestProperty("Accept-Language", "en-US")
		try
		{
			val code = c.responseCode
			if(code == 401 || code == 403)
				throw ScopeException("PSN didn't let this sign-in read your game list.")
			if(code !in 200..299)
				throw java.io.IOException("PSN answered with an error ($code).")
			return JSONObject(c.inputStream.bufferedReader().readText())
		}
		finally { c.disconnect() }
	}

	@Volatile private var account = 0 // bumped by forgetAccount()

	/** Signed out, or signed in again: that account's games and trophies go. Games seen running here stay. */
	fun forgetAccount()
	{
		synchronized(lock) {
			account++
			data = JSONObject().put("games", JSONArray()).put("updated", 0L)
			save("games.json", data)
			prefs.remove("trophies")
			save("prefs.json", prefs)
		}
	}

	/** The list from PSN. Keeps the last good one when PSN fails. */
	fun refresh(token: String)
	{
		if(busy) return
		busy = true
		val before = account
		try
		{
			val g = parseTitles(get("$API/trophy/v1/users/me/trophyTitles?limit=100&offset=0", token))
			if(before != account)
				return // signed out meanwhile
			data = JSONObject().put("games", JSONArray(g)).put("updated", System.currentTimeMillis()).put("error", "")
			Log.i(TAG, "Games: ${g.size} from PSN")
		}
		catch(e: ScopeException) { data.put("error", e.message).put("scope", true) }
		catch(e: Exception) { data.put("error", "Couldn't reach PSN (${e.message})."); Log.w(TAG, "Games: refresh failed: $e") }
		finally { save("games.json", data); busy = false }
		games().take(ROW_GAMES + 4).forEach { art(it.optString("icon_url"), true) }
	}

	private fun artFile(url: String): File
	{
		val h = MessageDigest.getInstance("SHA-1").digest(url.toByteArray()).joinToString("") { "%02x".format(it) }.take(20)
		return File(artDir, "$h.jpg")
	}

	fun hasArt(url: String) = url.isNotEmpty() && artFile(url).isFile

	/** A data: URL for the image, from disk or downloaded once ("" if none). */
	fun art(url: String, download: Boolean): String
	{
		if(!url.startsWith("https://"))
			return ""
		val f = artFile(url)
		if(!f.isFile)
		{
			if(!download) return ""
			try
			{
				val c = URL(url).openConnection() as HttpURLConnection
				c.connectTimeout = 10000; c.readTimeout = 10000
				c.setRequestProperty("User-Agent", "PSRelay")
				val b = c.inputStream.use { it.readBytes() }
				c.disconnect()
				if(b.isEmpty() || b.size > 3 * 1024 * 1024) return ""
				f.writeBytes(b)
				trimArt()
			}
			catch(e: Exception) { return "" }
		}
		val b = f.readBytes()
		val kind = if(b.size > 4 && b[0] == 0x89.toByte() && b[1] == 'P'.code.toByte()) "png" else "jpeg"
		return "data:image/$kind;base64," + Base64.encodeToString(b, Base64.NO_WRAP)
	}

	private fun trimArt()
	{
		val files = (artDir.listFiles() ?: arrayOf()).sortedBy { it.lastModified() }.toMutableList()
		var total = files.sumOf { it.length() }
		while(files.isNotEmpty() && total > ART_MAX_BYTES)
		{
			val f = files.removeAt(0); total -= f.length(); f.delete()
		}
	}

	/** The latest trophy's name for one game (fetched again when its count changes). */
	fun trophyDetail(id: String, token: String): JSONObject
	{
		val g = games().firstOrNull { it.optString("id") == id } ?: return JSONObject().put("latest", "")
		val tro = prefs.optJSONObject("trophies") ?: JSONObject().also { prefs.put("trophies", it) }
		var t = tro.optJSONObject(id) ?: JSONObject()
		if(g.optInt("earned") > 0 && t.optInt("earned", -1) != g.optInt("earned"))
		{
			try
			{
				val svc = g.optString("svc")
				val earned = get("$API/trophy/v1/users/me/npCommunicationIds/$id/trophyGroups/all/trophies?npServiceName=$svc", token).optJSONArray("trophies") ?: JSONArray()
				val names = get("$API/trophy/v1/npCommunicationIds/$id/trophyGroups/all/trophies?npServiceName=$svc", token).optJSONArray("trophies") ?: JSONArray()
				var last: JSONObject? = null
				for(i in 0 until earned.length())
				{
					val e = earned.getJSONObject(i)
					if(e.optBoolean("earned") && e.optString("earnedDateTime").isNotEmpty() && (last == null || e.optString("earnedDateTime") > last.optString("earnedDateTime")))
						last = e
				}
				var name = ""
				if(last != null) for(i in 0 until names.length()) { val n = names.getJSONObject(i); if(n.optInt("trophyId") == last.optInt("trophyId")) name = n.optString("trophyName") }
				t = JSONObject().put("latest", name).put("earned", g.optInt("earned"))
				synchronized(lock) { tro.put(id, t); save("prefs.json", prefs) }
			}
			catch(e: Exception) { Log.w(TAG, "Games: trophy detail failed: $e") }
		}
		return JSONObject().put("latest", t.optString("latest"))
	}

	/** Where the game probably sits on the console's own home row (PSN's order), or null. */
	private fun homePos(all: List<JSONObject>, id: String): Int? = all.indexOfFirst { it.optString("id") == id }.takeIf { it in 0 until ROW_GAMES }

	/** The row for one console, as the page draws it (same shape as Windows). */
	fun row(console: String, signedIn: Boolean): JSONObject
	{
		val all = games()
		val pinned = list("pinned"); val hidden = list("hidden")
		val here = seen.optJSONObject(console) ?: JSONObject()
		val seenNames = here.keys().asSequence().map { norm(here.optJSONObject(it)?.optString("name")) }.toSet()
		val tro = prefs.optJSONObject("trophies") ?: JSONObject()
		val out = JSONArray()
		val source: String
		if(all.isNotEmpty())
		{
			val byId = all.filter { it.optString("id") !in hidden }.associateBy { it.optString("id") }
			val ordered = pinned.mapNotNull { byId[it] } + all.filter { it.optString("id") in byId && it.optString("id") !in pinned }
			ordered.forEachIndexed { i, g ->
				val id = g.optString("id")
				out.put(JSONObject().put("id", id).put("name", g.optString("name")).put("platform", g.optString("platform"))
					.put("played_s", JSONObject.NULL).put("last_played", g.optString("last_played")).put("pinned", id in pinned)
					.put("seen_here", norm(g.optString("name")) in seenNames).put("progress", g.optInt("progress"))
					.put("latest", tro.optJSONObject(id)?.optString("latest") ?: "").put("home_pos", homePos(all, id) ?: JSONObject.NULL)
					.put("icon", if(i < ROW_GAMES + 4) art(g.optString("icon_url"), false) else ""))
			}
			source = "psn"
		}
		else
		{
			val items = here.keys().asSequence().map { it to here.getJSONObject(it) }.filter { it.first !in hidden }
				.sortedByDescending { it.second.optLong("last_seen") }.toList()
			items.forEachIndexed { k, (tid, v) ->
				out.put(JSONObject().put("id", tid).put("name", v.optString("name")).put("platform", if(tid.startsWith("PPSA")) "PS5" else "PS4")
					.put("played_s", JSONObject.NULL).put("last_played", java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", java.util.Locale.US).apply { timeZone = java.util.TimeZone.getTimeZone("UTC") }.format(java.util.Date(v.optLong("last_seen") * 1000)))
					.put("pinned", false).put("seen_here", true).put("progress", JSONObject.NULL).put("latest", "")
					.put("home_pos", if(k < ROW_GAMES) k else JSONObject.NULL).put("icon", ""))
			}
			source = if(items.isEmpty()) "none" else "seen"
		}
		return JSONObject().put("source", source).put("signed_in", signedIn).put("games", out)
			.put("updated", data.optLong("updated") / 1000).put("error", data.optString("error")).put("scope", data.optBoolean("scope"))
			.put("hidden", hidden.size)
	}

	fun needsArt() = games().take(ROW_GAMES + 4).any { it.optString("icon_url").startsWith("https://") && !hasArt(it.optString("icon_url")) }
}
