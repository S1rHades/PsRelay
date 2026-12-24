// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.content.Context
import android.util.AttributeSet
import android.view.LayoutInflater
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.TextView
import com.metallic.chiaki.R

/**
 * PSRelay v2.40: what lies over the stream on a TV, as on Windows: the overlay's
 * numbers, the orange edge while the connection is weak, and one notice card
 * (hold Options, a controller's battery, a picture the PS5 won't share).
 * Still views, changed on the activity's 5 s tick at most, so the TV draws
 * nothing new for them between changes; each is GONE when it has nothing to say.
 */
class StreamHud @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null): FrameLayout(context, attrs)
{
	init { LayoutInflater.from(context).inflate(R.layout.view_stream_hud, this, true) }

	private val numbers = findViewById<TextView>(R.id.hudNumbers)
	private val edge = findViewById<View>(R.id.hudEdge)
	private val pill = findViewById<TextView>(R.id.hudPill)
	private val card = findViewById<View>(R.id.hudCard)

	/** Settings, Reduce motion: things appear and go without fading. */
	var still = false
	private var weak = false
	private var cardUntil: Runnable? = null
	private var staying = false // the card stays until it's taken down (the PS5 is hiding its picture)

	private fun View.fade(show: Boolean, ms: Long)
	{
		animate().cancel()
		if(show)
		{
			if(visibility != VISIBLE) alpha = 0f
			visibility = VISIBLE
		}
		if(still)
		{
			alpha = 1f
			if(!show) visibility = GONE
		}
		else if(show || visibility == VISIBLE)
			animate().alpha(if(show) 1f else 0f).setDuration(ms).withEndAction { if(!show) visibility = GONE }.start()
	}

	/** The overlay's line; null: off. */
	fun numbers(h: StreamHistory?)
	{
		if(h == null) { numbers.visibility = GONE; return }
		val s = { id: Int, v: Double?, f: String -> "${v?.let { f.format(it) } ?: "–"} ${context.getString(id)}" }
		numbers.text = listOf(s(R.string.psrelay_unit_fps, h.fps.lastOrNull(), "%.0f"), s(R.string.psrelay_unit_ms, h.rttMs.lastOrNull(), "%.0f"),
			s(R.string.psrelay_unit_mbps, h.mbps.lastOrNull(), "%.1f"), s(R.string.psrelay_unit_lost, h.lostLastMinute?.toDouble(), "%.0f")).joinToString("    ")
		numbers.visibility = VISIBLE
	}

	/** The edge of light, and the words for the first seconds. */
	fun weak(now: Boolean)
	{
		if(now == weak) return
		weak = now
		edge.fade(now, 600)
		pill.setText(if(now) R.string.psrelay_hud_weak else R.string.psrelay_hud_steady)
		pill.fade(true, 200)
		pill.removeCallbacks(pillOff)
		pill.postDelayed(pillOff, if(now) 6000L else 2200L)
	}
	private val pillOff = Runnable { pill.fade(false, 200) }

	/** A notice; ms 0: until hideCard(). One that stays isn't replaced by one that passes. */
	fun card(icon: Int, title: String, sub: String, ms: Long)
	{
		if(staying && ms > 0) return
		staying = ms == 0L
		cardUntil?.let { card.removeCallbacks(it) }
		findViewById<ImageView>(R.id.hudCardIcon).setImageResource(icon)
		findViewById<TextView>(R.id.hudCardTitle).text = title
		findViewById<TextView>(R.id.hudCardSub).text = sub
		card.fade(true, 200)
		cardUntil = if(ms > 0) Runnable { card.fade(false, 200) }.also { card.postDelayed(it, ms) } else null
	}

	fun hideCard()
	{
		staying = false
		cardUntil?.let { card.removeCallbacks(it) }
		card.fade(false, 200)
	}

	companion object
	{
		/** The controller's battery is said at 20% and again at 8%, once each (as Windows says Low and Almost empty). */
		fun batteryStep(pct: Int) = when { pct <= 8 -> 2; pct <= 20 -> 1; else -> 0 }
	}
}
