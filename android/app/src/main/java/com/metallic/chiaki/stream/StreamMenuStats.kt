// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.AbsoluteSizeSpan
import android.text.style.ForegroundColorSpan
import android.text.style.StyleSpan
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import com.metallic.chiaki.R

/**
 * PSRelay v2.2: the last minute of the stream, for the stream menu's tiles, the
 * overlay and the weak connection's edge of light. One sample every 5 s from
 * the numbers the auto refresh already reads, so nothing new runs while
 * streaming.
 */
class StreamHistory
{
	companion object
	{
		const val KEEP = 12 // one minute at 5 s
		const val GAP_MS = 9000L // longer since the last sample: you were away, nothing was shown

		/** Enough of what the PS5 was asked for? Below this the tile can turn orange, as on Windows. */
		const val LOW_TARGET = 0.55
	}

	val fps = ArrayDeque<Double>()
	val rttMs = ArrayDeque<Double>()
	val mbps = ArrayDeque<Double>()
	val lost = ArrayDeque<Double>()
	var targetMbps = 0.0
		private set
	private var shownBefore = -1L
	private var lostBefore = 0L
	private var at = 0L

	/** shown and lostFrames only grow, so a sample is the difference from the one before. */
	fun push(targetKbps: Long, measuredKbps: Long, rttUs: Long, shown: Long, lostFrames: Long, nowMs: Long)
	{
		fun ArrayDeque<Double>.keep(v: Double) { addLast(v); while(size > KEEP) removeFirst() }
		val dt = nowMs - at
		if(shownBefore in 0..shown && dt in 1..GAP_MS)
		{
			fps.keep((shown - shownBefore) * 1000.0 / dt)
			lost.keep((lostFrames - lostBefore).coerceAtLeast(0).toDouble())
			mbps.keep(measuredKbps / 1000.0)
			if(rttUs > 0) rttMs.keep(rttUs / 1000.0)
		}
		shownBefore = shown; lostBefore = lostFrames; at = nowMs
		targetMbps = targetKbps / 1000.0
	}

	fun clear() { fps.clear(); rttMs.clear(); mbps.clear(); lost.clear(); targetMbps = 0.0; shownBefore = -1L }

	val lostLastMinute: Int? get() = if(lost.isEmpty()) null else lost.sum().toInt()

	/** Frames lost in both of the last two samples (10 s): Windows' "two of the last ten seconds" at this sampling. */
	val weak: Boolean get() = lost.size >= 2 && lost[lost.size - 1] > 0 && lost[lost.size - 2] > 0
}

/** The row of four read-only tiles above the menu's actions: the Windows Control Center's numbers, names and order. */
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

	/** The menu's title, then the tiles: the dialog's custom title, so it sits above the actions. */
	fun header(context: Context, title: String, h: StreamHistory, asked: Pair<Int, Double>): View = title(context, title, null).apply { addView(build(context, h, asked)) }

	/** A title, with a line under it for the questions. */
	fun title(context: Context, title: String, sub: String?): LinearLayout
	{
		val dp = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, 1f, context.resources.displayMetrics)
		return LinearLayout(context).apply {
			orientation = LinearLayout.VERTICAL
			isFocusable = false
			addView(TextView(context).apply {
				text = title; setTextColor(TEXT1); setTextSize(TypedValue.COMPLEX_UNIT_SP, 22f); typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
				gravity = Gravity.START; setPadding((24 * dp).toInt(), (16 * dp).toInt(), (24 * dp).toInt(), (8 * dp).toInt())
			})
			if(sub != null)
				addView(TextView(context).apply {
					id = R.id.sub
					text = sub; setTextColor(TEXT2); setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
					gravity = Gravity.START; setPadding((24 * dp).toInt(), 0, (24 * dp).toInt(), (12 * dp).toInt())
				})
		}
	}

	/** asked: this stream's frame rate and bitrate (Mbps). */
	fun build(context: Context, h: StreamHistory, asked: Pair<Int, Double>): View
	{
		val dp = { v: Float -> TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, context.resources.displayMetrics) }
		val row = LinearLayout(context).apply {
			orientation = LinearLayout.HORIZONTAL
			setPadding(dp(16f).toInt(), dp(4f).toInt(), dp(16f).toInt(), dp(8f).toInt())
			// Read-only: the D-pad goes straight to the actions below.
			isFocusable = false
			descendantFocusability = android.view.ViewGroup.FOCUS_BLOCK_DESCENDANTS
		}
		val s = { id: Int -> context.getString(id) }
		fun tile(caption: Int, value: String?, unit: Int, warn: Boolean, v: List<Double>? = null)
		{
			val t = LinearLayout(context).apply {
				orientation = LinearLayout.VERTICAL
				setPadding(dp(12f).toInt(), dp(8f).toInt(), dp(12f).toInt(), dp(8f).toInt())
				background = GradientDrawable().apply { cornerRadius = dp(12f); setColor(INK2); setStroke(dp(1f).toInt(), 0x14EEF0F5) }
			}
			val text = if(value == null) SpannableStringBuilder(s(R.string.psrelay_tile_wait)) else SpannableStringBuilder(value).apply {
				setSpan(AbsoluteSizeSpan(22, true), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
				setSpan(StyleSpan(Typeface.BOLD), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
				setSpan(ForegroundColorSpan(if(warn) WARN else TEXT1), 0, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
				append(" ").append(s(unit))
			}
			t.addView(TextView(context).apply { this.text = s(caption); setTextColor(TEXT2); setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f); maxLines = 1 })
			val number = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; minimumHeight = dp(30f).toInt() }
			number.addView(TextView(context).apply { this.text = text; setTextColor(TEXT2); setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f); maxLines = 1 })
			// The last minute, for the one number that tells how it felt, as on Windows.
			if(v != null) number.addView(Spark(context, v, asked.first * 0.5, asked.first * 1.05, if(warn) WARN else BLUE), LinearLayout.LayoutParams(0, dp(20f).toInt(), 1f).apply { marginStart = dp(8f).toInt() })
			t.addView(number)
			row.addView(t, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { if(row.childCount > 0) marginStart = dp(8f).toInt() })
		}
		val fps = h.fps.lastOrNull(); val slow = fps != null && fps < asked.first * 0.9
		// Orange only while the stream breaks up, as in the Windows Control Center.
		val bad = slow || h.weak
		val rtt = h.rttMs.lastOrNull(); val mbps = h.mbps.lastOrNull(); val lost = h.lostLastMinute
		tile(R.string.psrelay_tile_fps, fps?.let { "%.0f".format(it) }, R.string.psrelay_unit_fps, slow, h.fps)
		tile(R.string.psrelay_tile_delay, rtt?.let { "%.0f".format(it) }, R.string.psrelay_unit_ms, bad && rtt != null && rtt >= 80)
		tile(R.string.psrelay_tile_bitrate, mbps?.let { "%.1f".format(it) }, R.string.psrelay_unit_mbps, bad && h.targetMbps > 0 && h.targetMbps < asked.second * StreamHistory.LOW_TARGET)
		tile(R.string.psrelay_tile_lost, lost?.toString(), R.string.psrelay_unit_minute, bad && lost != null && lost > 0)
		return row
	}

	/** A small area chart of the last minute. */
	private class Spark(context: Context, val v: List<Double>, val lo: Double, val hi: Double, color: Int) : View(context)
	{
		private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color and 0xFFFFFF or 0x3C000000; style = Paint.Style.FILL }
		private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color; style = Paint.Style.STROKE; strokeWidth = 2 * context.resources.displayMetrics.density; strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND }
		override fun onDraw(c: Canvas)
		{
			if(v.size < 2) return
			val pad = line.strokeWidth
			val w = width - pad; val h = height - pad
			val x = { i: Int -> pad / 2 + i * (w - pad / 2) / (v.size - 1) }
			val y = { m: Double -> (pad / 2 + h * (1 - ((m - lo) / (hi - lo)).coerceIn(0.0, 1.0))).toFloat() }
			val p = Path().apply { moveTo(x(0), y(v[0])); for(i in 1 until v.size) lineTo(x(i), y(v[i])) }
			c.drawPath(Path(p).apply { lineTo(x(v.size - 1), height.toFloat()); lineTo(x(0), height.toFloat()); close() }, fill)
			c.drawPath(p, line)
		}
	}
}
