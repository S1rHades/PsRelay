// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.psn

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * PSRelay: the signed-in PSN account, encrypted with a key that never leaves
 * this device's Android Keystore (as Windows encrypts it for the Windows user).
 * Holds the tokens needed to connect through PSN; never the password.
 */
object PsnStore
{
	private const val KEY_ALIAS = "psrelay_psn"
	private const val FILE = "psn-account.bin"
	private val lock = Any()

	private fun key(): SecretKey
	{
		val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
		(ks.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
		val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
		gen.init(KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
			.setBlockModes(KeyProperties.BLOCK_MODE_GCM)
			.setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
			.build())
		return gen.generateKey()
	}

	private fun file(context: Context) = File(context.filesDir, FILE)

	fun save(context: Context, acc: PsnAuth.Account) = synchronized(lock)
	{
		val c = Cipher.getInstance("AES/GCM/NoPadding")
		c.init(Cipher.ENCRYPT_MODE, key())
		val body = c.doFinal(acc.toJson().toByteArray())
		file(context).writeText(Base64.encodeToString(c.iv, Base64.NO_WRAP) + ":" + Base64.encodeToString(body, Base64.NO_WRAP))
		// The pairing screen (RegistActivity) reads the account ID from here.
		context.getSharedPreferences("psrelay_psn", Context.MODE_PRIVATE).edit()
			.putString("account_id", acc.accountIdBase64).putString("online_id", acc.onlineId).apply()
	}

	fun load(context: Context): PsnAuth.Account? = synchronized(lock)
	{
		val f = file(context)
		if(!f.exists())
			return null
		try
		{
			val (iv, body) = f.readText().split(":").let { Base64.decode(it[0], Base64.NO_WRAP) to Base64.decode(it[1], Base64.NO_WRAP) }
			val c = Cipher.getInstance("AES/GCM/NoPadding")
			c.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv))
			PsnAuth.Account.fromJson(String(c.doFinal(body)))
		}
		catch(e: Exception) { null }
	}

	fun clear(context: Context) = synchronized(lock)
	{
		file(context).delete()
		context.getSharedPreferences("psrelay_psn", Context.MODE_PRIVATE).edit().clear().apply()
	}

	/** A fresh access token, saved (blocking): Sony may replace the refresh token on each use. */
	fun fresh(context: Context): PsnAuth.Account? = synchronized(lock)
	{
		val acc = load(context) ?: return null
		val f = PsnAuth.ensureFresh(acc)
		if(f !== acc)
			save(context, f)
		f
	}
}
