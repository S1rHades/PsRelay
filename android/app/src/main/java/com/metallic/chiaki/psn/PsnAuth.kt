// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.psn

import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLDecoder
import java.net.URLEncoder

/**
 * PSRelay: PSN sign-in, a port of psrelay/core/psn.py (Windows).
 *
 * The user signs in on Sony's own page; PSRelay never sees the password. Sony
 * redirects to the Remote Play redirect URL with a one-time code, which is
 * exchanged for a token whose info holds the account's user ID. The PSN
 * account ID that pairing needs is that user ID as 8 little-endian bytes.
 */
object PsnAuth
{
	// Sony's PS Remote Play OAuth client, as used by chiaki-ng.
	const val CLIENT_ID = "ba495a24-818c-472b-b12d-ff231c1b5745"
	private const val CLIENT_SECRET = "mvaiZkRsAsI1IBkY"
	const val REDIRECT_URI = "https://remoteplay.dl.playstation.net/remoteplay/redirect"
	private const val AUTH_BASE = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth"
	const val SCOPE = "psn:clientapp referenceDataService:countryConfig.read pushNotification:webSocket.desktop.connect sessionManager:remotePlaySession.system.update"

	class PsnException(message: String, cause: Throwable? = null): Exception(message, cause)

	data class Account(
		val onlineId: String,
		val userId: Long,
		// PSRelay v1.65: kept (encrypted, PsnStore) so it can connect through PSN, as on Windows.
		val refreshToken: String = "",
		val accessToken: String = "",
		val expiresAt: Long = 0, // ms since epoch
		val duid: String = "" // the device ID the sign-in was made with
	)
	{
		val accountIdBytes get() = accountIdFromUserId(userId)
		val accountIdBase64: String get() = android.util.Base64.encodeToString(accountIdBytes, android.util.Base64.NO_WRAP)
		val remoteReady get() = duid.isNotEmpty() && refreshToken.isNotEmpty()

		fun toJson(): String = JSONObject().put("online_id", onlineId).put("user_id", userId.toString())
			.put("refresh_token", refreshToken).put("access_token", accessToken).put("expires_at", expiresAt).put("duid", duid).toString()

		companion object
		{
			fun fromJson(text: String): Account? = try
			{
				val o = JSONObject(text)
				Account(o.getString("online_id"), o.getString("user_id").toLong(), o.optString("refresh_token"),
					o.optString("access_token"), o.optLong("expires_at"), o.optString("duid"))
			}
			catch(e: Exception) { null }
		}
	}

	// PSN connections (libchiaki holepunch.c) only accept a token signed in
	// with a device ID passed to the sign-in page; same format as
	// chiaki_holepunch_generate_client_device_uid and psrelay/core/psn.py.
	const val DUID_PREFIX = "0000000700410080"

	fun newDuid(): String
	{
		val b = ByteArray(16)
		java.security.SecureRandom().nextBytes(b)
		return DUID_PREFIX + b.joinToString("") { "%02x".format(it) }
	}

	fun authorizeUrl(duid: String) = authorizeUrl + "&duid=" + enc(duid)

	private fun enc(s: String) = URLEncoder.encode(s, "UTF-8").replace("+", "%20")

	val authorizeUrl: String get() = AUTH_BASE + "/authorize?" + listOf(
		"service_entity" to "urn:service-entity:psn",
		"response_type" to "code",
		"client_id" to CLIENT_ID,
		"redirect_uri" to REDIRECT_URI,
		"scope" to SCOPE,
		"request_locale" to "en_US",
		"ui" to "pr",
		"service_logo" to "ps",
		"layout_type" to "popup",
		"smcid" to "remoteplay",
		"prompt" to "always",
		"PlatformPrivacyWs1" to "minimal",
	).joinToString("&") { "${it.first}=${enc(it.second)}" }

	fun accountIdFromUserId(userId: Long) = ByteArray(8) { i -> (userId ushr (8 * i)).toByte() }

	private fun query(url: String): Map<String, String> =
		url.substringAfter('?', "").substringBefore('#').split('&').filter { it.isNotEmpty() }.associate {
			URLDecoder.decode(it.substringBefore('='), "UTF-8") to URLDecoder.decode(it.substringAfter('=', ""), "UTF-8")
		}

	/** The one-time code once the sign-in page lands on the redirect URL; null for any other page. */
	fun codeFromRedirect(url: String?): String?
	{
		if(url == null || !url.startsWith(REDIRECT_URI))
			return null
		val q = query(url)
		q["error"]?.let { throw PsnException("Sony didn't complete the sign-in (${q["error_description"] ?: it}).") }
		return q["code"]
	}

	private val basicAuth get() = "Basic " + android.util.Base64.encodeToString("$CLIENT_ID:$CLIENT_SECRET".toByteArray(), android.util.Base64.NO_WRAP)

	private fun request(url: String, form: String?, attempts: Int = 3, bearer: String? = null): JSONObject
	{
		var last: Exception? = null
		for(attempt in 1..attempts)
		{
			val conn = URL(url).openConnection() as HttpURLConnection
			try
			{
				conn.connectTimeout = 12000
				conn.readTimeout = 12000
				conn.setRequestProperty("Authorization", if(bearer != null) "Bearer $bearer" else basicAuth)
				if(bearer != null)
					conn.setRequestProperty("Accept-Language", "jp") // chiaki-ng sends this too
				conn.setRequestProperty("User-Agent", "PSRelay")
				if(form != null)
				{
					conn.requestMethod = "POST"
					conn.doOutput = true
					conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
					conn.outputStream.use { it.write(form.toByteArray()) }
				}
				val code = conn.responseCode
				if(code in 200..299)
					return JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
				val detail = try {
					JSONObject(conn.errorStream.bufferedReader().use { it.readText() }).let { it.optString("error_description", it.optString("error")) }
				} catch(e: Exception) { "" }
				if(code >= 500 && attempt < attempts) { Thread.sleep(1000L * attempt); continue }
				throw PsnException("Sony refused the sign-in ($code${if(detail.isNotEmpty()) ": $detail" else ""}). Try signing in again.")
			}
			catch(e: IOException)
			{
				last = e
				if(attempt < attempts) Thread.sleep(1000L * attempt)
			}
			finally
			{
				conn.disconnect()
			}
		}
		throw PsnException("Couldn't reach Sony's servers after $attempts tries (${last?.message}).", last)
	}

	private fun form(vararg kv: Pair<String, String>) = kv.joinToString("&") { "${it.first}=${enc(it.second)}" }

	/** Blocking: run off the main thread. */
	fun accountFromCode(code: String, duid: String = ""): Account
	{
		val tok = request("$AUTH_BASE/token", form("grant_type" to "authorization_code", "code" to code, "scope" to SCOPE, "redirect_uri" to REDIRECT_URI))
		val access = tok.optString("access_token")
		if(access.isEmpty())
			throw PsnException("Sony didn't return a sign-in token. Try again.")
		val info = request("$AUTH_BASE/token/${enc(access)}", null)
		val userId = info.optString("user_id").toLongOrNull()
			?: throw PsnException("Sony didn't return your account number. Try again.")
		return Account(info.optString("online_id").ifEmpty { "PSN account" }, userId,
			tok.optString("refresh_token"), access, System.currentTimeMillis() + tok.optLong("expires_in") * 1000, duid)
	}

	/** A fresh access token if this one expires within two minutes (blocking). */
	fun ensureFresh(acc: Account, marginMs: Long = 120_000): Account
	{
		if(acc.accessToken.isNotEmpty() && acc.expiresAt - marginMs > System.currentTimeMillis())
			return acc
		if(acc.refreshToken.isEmpty())
			throw PsnException("Your PSN sign-in has expired. Sign in again: press Up on home, then PlayStation account.")
		val tok = request("$AUTH_BASE/token", form("grant_type" to "refresh_token", "refresh_token" to acc.refreshToken, "scope" to SCOPE, "redirect_uri" to REDIRECT_URI))
		val access = tok.optString("access_token")
		if(access.isEmpty())
			throw PsnException("Your PSN sign-in has expired. Sign in again: press Up on home, then PlayStation account.")
		return acc.copy(accessToken = access, refreshToken = tok.optString("refresh_token").ifEmpty { acc.refreshToken },
			expiresAt = System.currentTimeMillis() + tok.optLong("expires_in") * 1000)
	}

	// Consoles on the account (libchiaki holepunch.c, psrelay/core/psn.py).
	const val DEVICE_LIST_URL = "https://web.np.playstation.com/api/cloudAssistedNavigation/v2/users/me/clients?platform=PS5&includeFields=device&limit=10&offset=0"

	data class PsnConsole(val duid: String, val name: String, val remotePlay: Boolean)

	fun parseDeviceList(data: JSONObject): List<PsnConsole>
	{
		val clients = data.optJSONArray("clients") ?: return listOf()
		return (0 until clients.length()).mapNotNull { i ->
			val c = clients.optJSONObject(i) ?: return@mapNotNull null
			val dev = c.optJSONObject("device") ?: return@mapNotNull null
			val duid = c.opt("duid") as? String ?: return@mapNotNull null
			val name = dev.opt("name") as? String ?: return@mapNotNull null
			val feats = dev.optJSONArray("enabledFeatures")
			PsnConsole(duid, name, feats != null && (0 until feats.length()).any { feats.optString(it) == "remotePlay" })
		}
	}

	fun listConsoles(accessToken: String) = parseDeviceList(request(DEVICE_LIST_URL, null, bearer = accessToken))
}
