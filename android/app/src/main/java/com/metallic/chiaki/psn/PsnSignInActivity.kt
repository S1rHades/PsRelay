// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.psn

import android.annotation.SuppressLint
import android.content.Context
import android.os.Bundle
import android.webkit.CookieManager
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * PSRelay: signs in to PSN on Sony's own page, once, to get the account ID
 * that pairing needs (as PXPlay does). The password goes only to Sony; the
 * tokens for connecting through PSN are kept encrypted (PsnStore).
 */
class PsnSignInActivity: AppCompatActivity()
{
	companion object
	{
		private const val PREFS = "psrelay_psn"
		private const val KEY_ONLINE_ID = "online_id"
		private const val KEY_ACCOUNT_ID = "account_id"

		/** The stored account ID (base64, as the pairing screen takes it) and online ID, if signed in. */
		fun stored(context: Context): Pair<String, String>?
		{
			val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
			val accountId = prefs.getString(KEY_ACCOUNT_ID, null) ?: return null
			return accountId to (prefs.getString(KEY_ONLINE_ID, null) ?: "")
		}
	}

	private lateinit var webView: WebView
	private var exchanging = false
	private val duid = PsnAuth.newDuid() // PSN connections need a sign-in tied to an ID for this device

	@SuppressLint("SetJavaScriptEnabled")
	override fun onCreate(savedInstanceState: Bundle?)
	{
		super.onCreate(savedInstanceState)
		// A fresh sign-in each time, like prompt=always on Windows.
		CookieManager.getInstance().removeAllCookies(null)
		webView = WebView(this)
		webView.settings.javaScriptEnabled = true
		webView.settings.domStorageEnabled = true
		webView.webViewClient = object: WebViewClient() {
			override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = handle(request.url.toString())
			@Deprecated("pre-API 24 path")
			override fun shouldOverrideUrlLoading(view: WebView, url: String) = handle(url)
		}
		setContentView(webView)
		webView.requestFocus()
		webView.loadUrl(PsnAuth.authorizeUrl(duid))
	}

	/** true when the URL is Sony's redirect, which is handled here instead of loaded. */
	private fun handle(url: String): Boolean
	{
		val code = try { PsnAuth.codeFromRedirect(url) } catch(e: PsnAuth.PsnException) { fail(e.message); return true }
		if(!url.startsWith(PsnAuth.REDIRECT_URI))
			return false
		if(code == null) { fail("Sony didn't return a sign-in code. Try again."); return true }
		if(exchanging)
			return true
		exchanging = true
		lifecycleScope.launch {
			try
			{
				val account = withContext(Dispatchers.IO) { PsnAuth.accountFromCode(code, duid).also { PsnStore.save(this@PsnSignInActivity, it) } }
				Toast.makeText(this@PsnSignInActivity, "Signed in as ${account.onlineId}", Toast.LENGTH_SHORT).show()
				setResult(RESULT_OK, android.content.Intent().putExtra("online_id", account.onlineId))
				finish()
			}
			catch(e: PsnAuth.PsnException) { fail(e.message) }
		}
		return true
	}

	private fun fail(message: String?)
	{
		Toast.makeText(this, message ?: "PSN sign-in failed.", Toast.LENGTH_LONG).show()
		setResult(RESULT_CANCELED, android.content.Intent().putExtra("error", message ?: "PSN sign-in failed."))
		finish()
	}

	@Deprecated("Back goes back in the sign-in page first")
	override fun onBackPressed()
	{
		if(webView.canGoBack()) webView.goBack() else super.onBackPressed()
	}
}
