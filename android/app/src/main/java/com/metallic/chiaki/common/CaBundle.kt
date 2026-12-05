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
 * trusted CAs (the same ones Android's own apps trust) to one PEM file and
 * points OpenSSL at it; curl is built with CURL_CA_FALLBACK (build.gradle).
 */
object CaBundle
{
	private const val FILE = "cacert.pem"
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
				val tmp = File(file.path + ".tmp")
				tmp.writeText(sb.toString())
				tmp.renameTo(file)
				Os.setenv("SSL_CERT_FILE", file.absolutePath, true)
				Log.i("PSRelay", "CA certificates for PSN: $n")
				done = true
			}
			catch(e: Exception)
			{
				Log.e("PSRelay", "Couldn't prepare the CA certificates for PSN", e)
			}
		}
	}
}
