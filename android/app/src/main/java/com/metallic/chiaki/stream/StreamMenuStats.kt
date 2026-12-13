// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.content.Context
import android.graphics.Canvas
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/**
 * PSRelay v2.2: the last minute of the stream, kept for the stream menu's
 * tiles, as the Windows Control Center's "Right now" row. One sample every
 * 5 s from the numbers the auto refresh already reads, so nothing new runs
 * while streaming.
 */
class StreamHistory
{
	companion object { const val KEEP = 12 } // one minute at 5 s

	val mbps = ArrayDeque<Double>()
	val rttMs = ArrayDeque<Double>()
	var targetMbps = 0.0
		private set
	private val lossSent = ArrayDeque<Long>()

	fun push(targetKbps: Long, measuredKbps: Long, lossCount: Long, rttUs: Long)
	{
		fun <T> ArrayDeque<T>.keep(v: T) { addLast(v); while(size > KEEP) removeFirst() }
		mbps.keep(measuredKbps / 1000.0)
		if(rttUs > 0) rttMs.keep(rttUs / 1000.0)
		lossSent.keep(lossCount)
		targetMbps = targetKbps / 1000.0
	}

	fun clear() { mbps.clear(); rttMs.clear(); lossSent.clear(); targetMbps = 0.0 }

	/** Loss reports sent in the last minute (the counter only grows). */
	val lostLastMinute: Long? get() = if(lossSent.size < 2) null else (lossSent.last() - lossSent.first()).coerceAtLeast(0)

	/** The same four bands as the Control Center's latency meter. */
	fun band(ms: Double): Int = when { ms < 40 -> 0; ms < 80 -> 1; ms < 120 -> 2; else -> 3 }
}

/** The row of three read-only tiles above the menu's actions. */
object StreamMenuStats
{
	// v2.13 "Night relay": the same tokens as the PC app (res/values/colors.xml
	// psr_*, psrelay/ui/web/style.css; tests/test_ux_guide.py checks they match).
	private const val GOOD = 0xFF4CC38A.toInt()   // psr_good
	private const val WARN = 0xFFF0954B.toInt()   // psr_warn (orange; amber is the live contact)
	private const val BAD = 0xFFFF8A8D.toInt()    // psr_bad
	private const val BLUE = 0xFF6EA8F2.toInt()   // psr_blue_2
	private const val TEXT1 = 0xFFEEF0F5.toInt()  // psr_tx_1
	private const val TEXT2 = 0xFFA3A9B8.toInt()  // psr_tx_2
	private const val INK2 = 0xE612151D.toInt()   // psr_ink_2 at 90%
	private val BAND_WORDS = arrayOf("Great", "Good", "OK", "Slow")
	private val BAND_COLORS = intArrayOf(GOOD, GOOD, WARN, BAD)

	/** The menu's title, then the tiles: the dialog's custom title, so it sits above the actions. */
	fun header(context: Context, title: String, h: StreamHistory): View
	{
		val dp = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, 1f, context.resources.displayMetrics)
		return LinearLayout(context).apply {
			orientation = LinearLayout.VERTICAL
			isFocusable = false
			addView(TextView(context).apply {
				text = title; setTextColor(TEXT1); setTextSize(TypedValue.COMPLEX_UNIT_SP, 22f); typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
				gravity = Gravity.START; setPadding((24 * dp).toInt(), (20 * dp).toInt(), (24 * dp).toInt(), (12 * dp).toInt())
			})
			addView(build(context, h))
		}
	}

	fun build(context: Context, h: StreamHistory): View
	{
		val dp = { v: Float -> TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, context.resources.displayMetrics) }
		val row = LinearLayout(context).apply {
			orientation = LinearLayout.HORIZONTAL
			setPadding(dp(16f).toInt(), dp(4f).toInt(), dp(16f).toInt(), dp(8f).toInt())
			// Read-only: the D-pad goes straight to the actions below.
			isFocusable = false
			descendantFocusability = android.view.ViewGroup.FOCUS_BLOCK_DESCENDANTS
		}
		fun tile(caption: String, value: String, valueColor: Int, sub: String, extra: View?): View
		{
			val t = LinearLayout(context).apply {
				orientation = LinearLayout.VERTICAL
				setPadding(dp(16f).toInt(), dp(12f).toInt(), dp(16f).toInt(), dp(12f).toInt())
				background = GradientDrawable().apply { cornerRadius = dp(16f); setColor(INK2); setStroke(dp(1f).toInt(), 0x14EEF0F5) }
			}
			t.addView(TextView(context).apply { text = caption; setTextColor(TEXT2); setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f) })
			t.addView(TextView(context).apply { text = value; setTextColor(valueColor); setTextSize(TypedValue.COMPLEX_UNIT_SP, 24f); typeface = Typeface.DEFAULT_BOLD })
			extra?.let { t.addView(it, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(28f).toInt()).apply { topMargin = dp(4f).toInt(); bottomMargin = dp(4f).toInt() }) }
			t.addView(TextView(context).apply { text = sub; setTextColor(TEXT2); setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f); maxLines = 2 })
			return t
		}
		val lp = { LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(8f).toInt() } }

		// Bitrate: the last minute and the PS5's aim, as on Windows.
		val now = h.mbps.lastOrNull()
		row.addView(tile("Bitrate · last minute", now?.let { "%.1f Mbps".format(it) } ?: "Measuring",
			if(now == null) TEXT2 else TEXT1,
			if(h.targetMbps > 0) "PS5 aims for %.0f".format(h.targetMbps) else "",
			Spark(context, h.mbps.toList(), h.targetMbps)), lp())

		// Round trip: one word and its colour, with the number.
		val rtt = h.rttMs.lastOrNull()
		val b = rtt?.let { h.band(it) }
		row.addView(tile("Round trip", b?.let { BAND_WORDS[it] } ?: "Measuring", b?.let { BAND_COLORS[it] } ?: TEXT2,
			rtt?.let { "%.0f ms to your PS5 and back".format(it) } ?: "", b?.let { Bands(context, it) }), lp())

		// Picture: repairs asked of the PS5 in the last minute.
		val lost = h.lostLastMinute
		row.addView(tile("Picture", when { lost == null -> "Measuring"; lost == 0L -> "Clean"; lost <= 3 -> "A few repairs"; else -> "Repairing" },
			when { lost == null -> TEXT2; lost == 0L -> GOOD; lost <= 3 -> WARN; else -> BAD },
			lost?.let { if(it == 1L) "1 repair, last minute" else "$it repairs, last minute" } ?: "", null),
			LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
		return row
	}

	/** A small area chart with a dashed line where the PS5 aims. */
	private class Spark(context: Context, val v: List<Double>, val aim: Double) : View(context)
	{
		private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0x476EA8F2; style = Paint.Style.FILL }
		private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = BLUE; style = Paint.Style.STROKE; strokeWidth = 3f; strokeJoin = Paint.Join.ROUND }
		private val dash = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0x99FFFFFF.toInt(); style = Paint.Style.STROKE; strokeWidth = 2f; pathEffect = DashPathEffect(floatArrayOf(8f, 8f), 0f) }
		override fun onDraw(c: Canvas)
		{
			if(v.size < 2) return
			val w = width.toFloat(); val h = height.toFloat()
			val top = maxOf(5.0, aim, v.maxOrNull() ?: 0.0) * 1.2
			val x = { i: Int -> i * w / (v.size - 1) }
			val y = { m: Double -> (h - m / top * h).toFloat() }
			val p = Path().apply { moveTo(0f, y(v[0])); for(i in 1 until v.size) lineTo(x(i), y(v[i])) }
			c.drawPath(Path(p).apply { lineTo(w, h); lineTo(0f, h); close() }, fill)
			c.drawPath(p, line)
			if(aim > 0) c.drawLine(0f, y(aim), w, y(aim), dash)
		}
	}

	/** Four segments, Great to Slow; the band it's in is lit. */
	private class Bands(context: Context, val lit: Int) : View(context)
	{
		private val p = Paint(Paint.ANTI_ALIAS_FLAG)
		override fun onDraw(c: Canvas)
		{
			val gap = 6f; val segW = (width - gap * 3) / 4; val hh = height * 0.35f; val y0 = (height - hh) / 2
			for(i in 0 until 4)
			{
				p.color = if(i == lit) BAND_COLORS[i] else 0x24EEF0F5
				val x0 = i * (segW + gap)
				c.drawRoundRect(x0, y0, x0 + segW, y0 + hh, hh / 2, hh / 2, p)
			}
		}
	}
}
