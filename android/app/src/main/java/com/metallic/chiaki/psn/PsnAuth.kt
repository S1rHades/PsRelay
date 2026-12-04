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
	// Sony's PS Remote Play OAuth client, as used by chiaki-ng and PXPlay.
	const val CLIENT_ID = "ba495a24-818c-472b-b12d-ff231c1b5745"
	private const val CLIENT_SECRET = "mvaiZkRsAsI1IBkY"
	const val REDIRECT_URI = "https://remoteplay.dl.playstation.net/remoteplay/redirect"
	private const val AUTH_BASE = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth"
	const val SCOPE = "psn:clientapp referenceDataService:countryConfig.read pushNotification:webSocket.desktop.connect sessionManager:remotePlaySession.system.update"

	class PsnException(message: String, cause: Throwable? = null): Exception(message, cause)

	data class Account(val onlineId: String, val userId: Long)
	{
		val accountIdBytes get() = accountIdFromUserId(userId)
	}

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

	private fun request(url: String, form: String?, attempts: Int = 3): JSONObject
	{
		var last: Exception? = null
		for(attempt in 1..attempts)
		{
			val conn = URL(url).openConnection() as HttpURLConnection
			try
			{
				conn.connectTimeout = 12000
				conn.readTimeout = 12000
				conn.setRequestProperty("Authorization", basicAuth)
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

	/** Blocking: run off the main thread. */
	fun accountFromCode(code: String): Account
	{
		val form = listOf("grant_type" to "authorization_code", "code" to code, "scope" to SCOPE, "redirect_uri" to REDIRECT_URI)
			.joinToString("&") { "${it.first}=${enc(it.second)}" }
		val access = request("$AUTH_BASE/token", form).optString("access_token")
		if(access.isEmpty())
			throw PsnException("Sony didn't return a sign-in token. Try again.")
		val info = request("$AUTH_BASE/token/${enc(access)}", null)
		val userId = info.optString("user_id").toLongOrNull()
			?: throw PsnException("Sony didn't return your account number. Try again.")
		return Account(info.optString("online_id").ifEmpty { "PSN account" }, userId)
	}
}
