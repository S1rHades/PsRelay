// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.BitmapFactory
import android.media.tv.TvContract
import android.net.Uri
import android.os.Build
import android.util.Log
import androidx.annotation.RequiresApi
import com.metallic.chiaki.R
import org.json.JSONArray

/**
 * PSRelay v2.39: a row on the TV's own home screen with one card per PS5; a
 * card opens PSRelay and connects straight away. Written again only when the
 * list of PS5s changes, never during a stream.
 */
object HomeCards
{
	const val ACTION_CONNECT = "io.psrelay.tv.CONNECT"
	const val EXTRA_PS5 = "ps5"
	private const val PREFS = "psr_home_cards"

	/** The PS5 a card was pressed for, until the page takes it (HomeActivity). */
	@Volatile private var wanted: String? = null

	/** What a card keeps to find its PS5 again: moving the list around or renaming must not connect another one. */
	fun keyOf(nickname: String, duid: String, host: String) = nickname.ifEmpty { duid.ifEmpty { host } }

	private fun keys(consoles: JSONArray) = (0 until consoles.length()).map { i -> consoles.getJSONObject(i).let { keyOf(it.optString("nickname"), it.optString("duid"), it.optString("host")) } }

	fun want(intent: Intent) { if(intent.action == ACTION_CONNECT) wanted = intent.getStringExtra(EXTRA_PS5) }

	/** The place in the list of the PS5 whose card was pressed, once; -1: none, or it's gone. */
	fun take(consoles: JSONArray): Int
	{
		val key = wanted ?: return -1
		wanted = null
		return keys(consoles).indexOf(key)
	}

	fun update(context: Context, consoles: JSONArray)
	{
		if(Build.VERSION.SDK_INT < Build.VERSION_CODES.O || !context.packageManager.hasSystemFeature(PackageManager.FEATURE_LEANBACK))
			return
		val cards = keys(consoles).mapIndexed { i, key -> key to consoles.getJSONObject(i).optString("name") }
		val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
		if(prefs.getString("cards", null) == cards.toString())
			return
		try
		{
			write(context, cards)
			prefs.edit().putString("cards", cards.toString()).apply()
		}
		catch(e: Exception) { Log.w("PSRelay", "the TV's home screen didn't take the PS5 cards: $e") } // tried again at the next start
	}

	@RequiresApi(Build.VERSION_CODES.O)
	private fun write(context: Context, cards: List<Pair<String, String>>)
	{
		val db = context.contentResolver
		db.delete(TvContract.Channels.CONTENT_URI, null, null) // only this app's own rows; its cards go with them
		if(cards.isEmpty())
			return
		val home = Intent(context, HomeActivity::class.java)
		val row = ContentValues().apply {
			put(TvContract.Channels.COLUMN_TYPE, TvContract.Channels.TYPE_PREVIEW)
			put(TvContract.Channels.COLUMN_DISPLAY_NAME, "PSRelay")
			put(TvContract.Channels.COLUMN_APP_LINK_INTENT_URI, Intent(home).setAction(Intent.ACTION_MAIN).toUri(Intent.URI_INTENT_SCHEME))
		}
		val channel = ContentUris.parseId(db.insert(TvContract.Channels.CONTENT_URI, row) ?: throw IllegalStateException("no row"))
		val logo = BitmapFactory.decodeResource(context.resources, R.mipmap.ic_launcher)
		if(logo != null)
			db.openOutputStream(TvContract.buildChannelLogoUri(channel))?.use { logo.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) }
		for((key, name) in cards)
			db.insert(TvContract.PreviewPrograms.CONTENT_URI, ContentValues().apply {
				put(TvContract.PreviewPrograms.COLUMN_CHANNEL_ID, channel)
				put(TvContract.PreviewPrograms.COLUMN_TYPE, TvContract.PreviewPrograms.TYPE_CLIP)
				put(TvContract.PreviewPrograms.COLUMN_TITLE, name)
				put(TvContract.PreviewPrograms.COLUMN_SHORT_DESCRIPTION, context.getString(R.string.psrelay_card_sub))
				put(TvContract.PreviewPrograms.COLUMN_POSTER_ART_URI, Uri.parse("android.resource://${context.packageName}/${R.drawable.psr_home_card}").toString())
				put(TvContract.PreviewPrograms.COLUMN_POSTER_ART_ASPECT_RATIO, TvContract.PreviewPrograms.ASPECT_RATIO_16_9)
				put(TvContract.PreviewPrograms.COLUMN_INTENT_URI, Intent(home).setAction(ACTION_CONNECT).putExtra(EXTRA_PS5, key).toUri(Intent.URI_INTENT_SCHEME))
			})
		TvContract.requestChannelBrowsable(context, channel) // Android shows an app's first row without asking
		Log.i("PSRelay", "the TV's home screen has ${cards.size} PS5 card(s)")
	}
}
