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
 *
 * v1.78: curl is told this file's real path at run time (PSRELAY_CA_FILE,
 * read by every curl handle libchiaki makes: patch_android_ca in
 * scripts/patch_libchiaki.py). v1.67 built a fixed path into curl,
 * /data/data/io.psrelay.tv/files, which is only the files dir of Android's
 * primary user: on a TV with another profile curl couldn't open it and every
 * PSN connect failed with "Problem with the SSL CA cert" (7 Dec, v1.77). And
 * a device whose own store can't be read still gets Mozilla's list.
 */
object CaBundle
{
	private const val FILE = "cacert.pem"
	/** The variable every libchiaki curl handle reads its CA file from (v1.78). */
	const val ENV = "PSRELAY_CA_FILE"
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
				val sb = StringBuilder()
				var n = 0
				try
				{
					val ks = KeyStore.getInstance("AndroidCAStore").apply { load(null) }
					for(alias in ks.aliases())
					{
						val cert = ks.getCertificate(alias) as? X509Certificate ?: continue
						sb.append("-----BEGIN CERTIFICATE-----\n")
						sb.append(Base64.encodeToString(cert.encoded, Base64.DEFAULT))
						sb.append("-----END CERTIFICATE-----\n")
						n++
					}
				}
				catch(e: Exception)
				{
					// Mozilla's list below still lets curl reach Sony.
					Log.w("PSRelay", "Couldn't read Android's CA certificates, using Mozilla's only", e)
				}
				val mozilla = context.resources.openRawResource(com.metallic.chiaki.R.raw.psrelay_cacert).bufferedReader().use { it.readText() }
				n += Regex("-----BEGIN CERTIFICATE-----").findAll(mozilla).count()
				sb.append(mozilla)
				val tmp = File(file.path + ".tmp")
				tmp.writeText(sb.toString())
				if(!tmp.renameTo(file))
				{
					file.delete()
					if(!tmp.renameTo(file))
						throw java.io.IOException("couldn't move ${tmp.path} to ${file.path}")
				}
				val path = file.absolutePath
				Os.setenv(ENV, path, true) // curl (libchiaki), v1.78
				Os.setenv("SSL_CERT_FILE", path, true) // OpenSSL's own default
				Log.i("PSRelay", "CA certificates for PSN: $n in $path (${file.length()} bytes, readable ${file.canRead()})")
				done = true
			}
			catch(e: Exception)
			{
				Log.e("PSRelay", "Couldn't prepare the CA certificates for PSN at ${file.absolutePath}", e)
			}
		}
	}
}
