// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ListView
import android.widget.TextView
import androidx.appcompat.view.ContextThemeWrapper
import com.metallic.chiaki.R
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * What lies over a stream on a TV, drawn for real at a TV's size (960 x 540 dp):
 * every text fits, everything stays inside the 5% a TV may cut off. The pictures
 * go to app/build/look (the android-look artifact in CI).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w960dp-h540dp-land-television-xhdpi")
class StreamLookTest
{
	private val c = ContextThemeWrapper(RuntimeEnvironment.getApplication(), R.style.StreamTheme)
	private val d = c.resources.displayMetrics.density
	private val w = (960 * d).toInt()
	private val h = (540 * d).toInt()

	private val history = StreamHistory().apply {
		for(i in 0..12)
			push(38_000, listOf(18_200L, 24_500, 21_000, 9_800, 26_400)[i % 5], listOf(24_000L, 26_000, 23_000, 31_000)[i % 4], i * 299L, if(i > 9) 2L else 0L, 1L + i * 5000L)
	}

	private fun panel(header: View, rows: MenuRows<*>, width: Double): View
	{
		val list = ListView(c).apply { adapter = rows; divider = null; setPadding(16, 8, 16, 16) }
		return LinearLayout(c).apply {
			orientation = LinearLayout.VERTICAL
			setBackgroundResource(R.drawable.psr_menu_panel)
			addView(header)
			addView(list, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0).apply {
				// A dialog measures the whole list: so does this.
				var tall = 0
				for(i in 0 until rows.count) tall += rows.getView(i, null, list).also { it.measure(View.MeasureSpec.makeMeasureSpec((w * width).toInt() - 32, View.MeasureSpec.EXACTLY), 0) }.measuredHeight
				height = tall + 24
			})
			layoutParams = FrameLayout.LayoutParams((w * width).toInt(), FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.START or Gravity.CENTER_VERTICAL).apply { marginStart = (w * 0.05).toInt() }
		}
	}

	private fun all(v: View): List<View> = listOf(v) + if(v is ViewGroup) (0 until v.childCount).flatMap { all(v.getChildAt(it)) } else emptyList()

	private fun draw(name: String, vararg views: View)
	{
		val root = FrameLayout(c).apply { setBackgroundColor(0xFF1D2B24.toInt()) }
		views.forEach { root.addView(it) }
		root.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY))
		root.layout(0, 0, w, h)
		val pic = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
		root.draw(Canvas(pic))
		File("build/look").mkdirs()
		File("build/look/$name.png").outputStream().use { pic.compress(Bitmap.CompressFormat.PNG, 100, it) }
		for(t in all(root).filterIsInstance<TextView>().filter { it.isShown })
		{
			val l = t.layout
			assertTrue("$name: \"${t.text}\" is cut off", l.height <= t.height && (0 until l.lineCount).all { l.getLineWidth(it) <= t.width + 1 && l.getEllipsisCount(it) == 0 })
			val at = IntArray(2); t.getLocationInWindow(at)
			assertTrue("$name: \"${t.text}\" is too near the edge (${at[0]}, ${at[1]})", at[0] >= w * 0.05 - 1 && at[0] + t.width <= w * 0.95 + 1 && at[1] >= h * 0.05 - 1 && at[1] + t.height <= h * 0.95 + 1)
		}
	}

	@Test
	fun streamMenu()
	{
		for((name, p) in listOf("menu-pad" to ButtonPrompts.PLAYSTATION, "menu-remote" to ButtonPrompts.REMOTE))
			draw(name, panel(StreamMenuStats.header(c, "PSRelay · DualSense Wireless Controller", history, 60 to 40.0), StreamMenu.rows(c, p, true, 30, 27), 0.6))
		draw("menu-start", panel(StreamMenuStats.header(c, "PSRelay", StreamHistory(), 60 to 40.0), StreamMenu.rows(c, ButtonPrompts.XBOX, false, 0, 1), 0.6))
	}

	@Test
	fun questions()
	{
		draw("end", panel(StreamMenuStats.title(c, c.getString(R.string.psrelay_end_title), c.getString(R.string.psrelay_end_so_far, 84)), StreamMenu.endRows(c), 0.44))
		draw("sleep", panel(StreamMenuStats.title(c, c.getString(R.string.psrelay_sleep_title), c.getString(R.string.psrelay_sleep_sub, 42)), StreamMenu.endRows(c), 0.44))
	}

	@Test
	fun overTheGame()
	{
		fun hud(f: StreamHud.() -> Unit) = StreamHud(c).apply { still = true; f() }
		draw("hud-weak", hud { numbers(history); weak(true) })
		draw("hud-hold", hud { card(R.drawable.psr_pad, c.getString(R.string.psrelay_hud_hold, "Options"), c.getString(R.string.psrelay_hud_hold_sub), 8000L) })
		draw("hud-battery", hud { numbers(history); card(R.drawable.psr_pad, c.getString(R.string.psrelay_hud_battery_low), c.getString(R.string.psrelay_hud_battery_sub, "DualSense Wireless Controller", 18), 6000L) })
		draw("hud-hidden", hud { card(R.drawable.psr_ps5_off, c.getString(R.string.psrelay_hud_hidden), c.getString(R.string.psrelay_hud_hidden_sub), 0L) })
	}

	@Test
	fun aCardThatStaysIsNotReplaced()
	{
		val hud = StreamHud(c).apply { still = true }
		hud.card(R.drawable.psr_ps5_off, "Hidden", "", 0L)
		hud.card(R.drawable.psr_pad, "Battery low", "", 6000L)
		assertTrue(hud.findViewById<TextView>(R.id.hudCardTitle).text == "Hidden")
		hud.hideCard()
		assertTrue(hud.findViewById<View>(R.id.hudCard).visibility == View.GONE)
	}
}
