// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.common

import android.content.Context
import android.system.Os
import android.util.Base64
import android.util.Log
import java.io.File
import java.security.KeyStore
import java.security.cert.X509Certificate

/**
 * PSRelay v1.66: the CA certificates libcurl needs for PSN's HTTPS.
 *
 * libchiaki's PSN connection (holepunch.c) talks to Sony with libcurl over
 * OpenSSL. On Windows curl uses the Windows certificate store; on Android it
 * had none, so every request to Sony failed and connecting through PSN
 * failed within 2 seconds (v1.65, on the Shield). This writes the device's
 * trusted CAs (the same ones Android's own apps trust) to one PEM file.
 *
 * v1.67: plus Mozilla's CA list (res/raw/psrelay_cacert.pem, from certifi,
 * MPL-2.0), so an older TV box with outdated roots still trusts Sony's. And
 * curl is built to read this file for every connection (CURL_CA_BUNDLE in
 * build.gradle): v1.66 only pointed OpenSSL at it through SSL_CERT_FILE,
 * which curl itself didn't know about, so chiaki-ng's certificate-chain
 * repair had no trust store to work from.
 */
object CaBundle
{
	private const val FILE = "cacert.pem"
	/** Where curl reads it (CURL_CA_BUNDLE in build.gradle). */
	const val CURL_PATH = "/data/data/io.psrelay.tv/files/cacert.pem"
	@Volatile private var done = false

	fun install(context: Context)
	{
		if(done)
			return
		synchronized(this) {
			if(done)
				return
			val file = File(context.filesDir, FILE)
			try
			{
				val ks = KeyStore.getInstance("AndroidCAStore").apply { load(null) }
				val sb = StringBuilder()
				var n = 0
				for(alias in ks.aliases())
				{
					val cert = ks.getCertificate(alias) as? X509Certificate ?: continue
					sb.append("-----BEGIN CERTIFICATE-----\n")
					sb.append(Base64.encodeToString(cert.encoded, Base64.DEFAULT))
					sb.append("-----END CERTIFICATE-----\n")
					n++
				}
				val mozilla = context.resources.openRawResource(com.metallic.chiaki.R.raw.psrelay_cacert).bufferedReader().use { it.readText() }
				n += Regex("-----BEGIN CERTIFICATE-----").findAll(mozilla).count()
				sb.append(mozilla)
				val tmp = File(file.path + ".tmp")
				tmp.writeText(sb.toString())
				tmp.renameTo(file)
				Os.setenv("SSL_CERT_FILE", file.absolutePath, true)
				Log.i("PSRelay", "CA certificates for PSN: $n")
				if(file.canonicalPath != File(CURL_PATH).canonicalPath)
					Log.w("PSRelay", "CA certificates are at ${file.canonicalPath}, but curl reads $CURL_PATH")
				done = true
			}
			catch(e: Exception)
			{
				Log.e("PSRelay", "Couldn't prepare the CA certificates for PSN", e)
			}
		}
	}
}
