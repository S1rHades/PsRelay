// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.content.Context
import android.view.InputDevice
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.BaseAdapter
import android.widget.ImageView
import android.widget.TextView
import com.metallic.chiaki.R

/** PSRelay: which glyphs to show, from what is in the user's hands. REMOTE (v2.40): the TV's own remote. */
enum class ButtonPrompts(val confirm: String, val back: String, val menu: String)
{
	PLAYSTATION("\u2715", "\u25EF", "Options"),   // Cross, Circle
	XBOX("A", "B", "Menu"),
	REMOTE("OK", "Back", "Back");

	companion object
	{
		const val SONY_VENDOR_ID = 0x054C

		fun forVendor(vendorId: Int) = if(vendorId == SONY_VENDOR_ID) PLAYSTATION else XBOX

		fun isPad(sources: Int) = sources and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD

		fun forDevice(device: InputDevice) = if(isPad(device.sources)) forVendor(device.vendorId) else REMOTE
	}
}

/** One list of rows with a round icon, a label and a line saying what each does: the stream menu and its questions. */
class MenuRows<T>(val rows: List<Row<T>>): BaseAdapter()
{
	class Row<T>(val id: T, val label: String, var sub: String, val icon: Int, val end: Boolean = false)

	override fun getCount() = rows.size
	override fun getItem(position: Int): Any = rows[position]
	override fun getItemId(position: Int) = position.toLong()
	override fun getView(position: Int, convertView: View?, parent: ViewGroup): View
	{
		val v = convertView ?: LayoutInflater.from(parent.context).inflate(R.layout.item_stream_menu, parent, false)
		val row = rows[position]
		v.findViewById<TextView>(R.id.label).text = row.label
		v.findViewById<TextView>(R.id.sub).text = row.sub
		val icon = v.findViewById<ImageView>(R.id.icon)
		icon.setImageResource(row.icon)
		icon.setBackgroundResource(if(row.end) R.drawable.psr_menu_circle_end else R.drawable.psr_menu_circle)
		return v
	}

	fun say(id: T, sub: String)
	{
		rows.first { it.id == id }.sub = sub
		notifyDataSetChanged()
	}
}

/**
 * PSRelay: the in-stream menu, with the names, order and look of the Windows
 * Control Center (UX laws: similarity, serial position). Still a list, so the
 * TV's D-pad and A/Cross/OK work. v2.40: Overlay and Sleep timer, and End
 * stream asks first, with Keep playing picked, as on Windows (it used to need
 * a second press).
 */
object StreamMenu
{
	const val HOLD_MS = 600L

	enum class Item { RESUME, RECONNECT, OVERLAY, TIMER, END }
	enum class End { KEEP, END, REST }

	/** The sleep timer's stops: off, 30, 60, 90 minutes, off again. */
	fun nextTimer(minutes: Int) = if(minutes >= 90) 0 else minutes + 30

	fun overlaySays(c: Context, on: Boolean) = c.getString(if(on) R.string.psrelay_stream_menu_overlay_on else R.string.psrelay_stream_menu_overlay_off)

	fun timerSays(c: Context, minutes: Int, leftMinutes: Int) = when
	{
		minutes == 0 -> c.getString(R.string.psrelay_stream_menu_timer_off)
		else -> c.getString(R.string.psrelay_stream_menu_timer_on, leftMinutes)
	}

	fun rows(c: Context, prompts: ButtonPrompts, overlay: Boolean, timer: Int, leftMinutes: Int) = MenuRows(listOf(
		MenuRows.Row(Item.RESUME, c.getString(R.string.psrelay_stream_menu_back_to_game), c.getString(R.string.psrelay_stream_menu_resume_sub, prompts.back), R.drawable.psr_menu_play),
		MenuRows.Row(Item.RECONNECT, c.getString(R.string.psrelay_stream_menu_reconnect), c.getString(R.string.psrelay_stream_menu_reconnect_sub), R.drawable.psr_menu_refresh),
		MenuRows.Row(Item.OVERLAY, c.getString(R.string.psrelay_stream_menu_overlay), overlaySays(c, overlay), R.drawable.psr_menu_overlay),
		MenuRows.Row(Item.TIMER, c.getString(R.string.psrelay_stream_menu_timer), timerSays(c, timer, leftMinutes), R.drawable.psr_menu_timer),
		MenuRows.Row(Item.END, c.getString(R.string.psrelay_stream_menu_end), c.getString(R.string.psrelay_stream_menu_end_sub), R.drawable.psr_menu_power, true)))

	/** "End the stream?" and the sleep timer's "Still playing?". */
	fun endRows(c: Context) = MenuRows(listOf(
		MenuRows.Row(End.KEEP, c.getString(R.string.psrelay_end_keep), c.getString(R.string.psrelay_end_keep_sub), R.drawable.psr_menu_play),
		MenuRows.Row(End.END, c.getString(R.string.psrelay_stream_menu_end), c.getString(R.string.psrelay_end_end_sub), R.drawable.psr_menu_power, true),
		MenuRows.Row(End.REST, c.getString(R.string.psrelay_end_rest), c.getString(R.string.psrelay_end_rest_sub), R.drawable.psr_menu_rest, true)))
}
