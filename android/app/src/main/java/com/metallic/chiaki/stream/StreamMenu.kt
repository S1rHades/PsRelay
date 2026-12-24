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

/** PSRelay: which glyphs to show, from the controller in the user's hands. */
enum class ButtonPrompts(val confirm: String, val back: String)
{
	PLAYSTATION("\u2715", "\u25EF"),   // Cross, Circle
	XBOX("A", "B");

	companion object
	{
		const val SONY_VENDOR_ID = 0x054C

		fun forVendor(vendorId: Int) = if(vendorId == SONY_VENDOR_ID) PLAYSTATION else XBOX

		fun forDevice(device: InputDevice) = forVendor(device.vendorId)
	}
}

/**
 * PSRelay: the in-stream menu, as on Windows: Resume, Reconnect, and
 * End stream, which needs a second press (v1.59) so a stray press can't end it.
 * v1.88 (UX laws: similarity, aesthetic-usability, serial position): the same
 * names, order and look as the Windows Control Center, a round icon and one
 * line saying what each does. Still a list, so the TV's D-pad and A/Cross
 * work exactly as before.
 */
class StreamMenu(context: Context, prompts: ButtonPrompts)
{
	companion object
	{
		const val HOLD_MS = 600L
	}

	enum class Choice { BACK_TO_GAME, RECONNECT, END_STREAM, ARMED }

	private class Item(var label: String, var sub: String, val icon: Int, val circle: Int)

	private val endAgain = context.getString(R.string.psrelay_stream_menu_end_again)
	private val endAgainSub = context.getString(R.string.psrelay_stream_menu_end_again_sub, prompts.confirm)

	private val items = listOf(
		Item(context.getString(R.string.psrelay_stream_menu_back_to_game), context.getString(R.string.psrelay_stream_menu_resume_sub, prompts.back), R.drawable.psr_menu_play, R.drawable.psr_menu_circle),
		Item(context.getString(R.string.psrelay_stream_menu_reconnect), context.getString(R.string.psrelay_stream_menu_reconnect_sub), R.drawable.psr_menu_refresh, R.drawable.psr_menu_circle),
		Item(context.getString(R.string.psrelay_stream_menu_end), context.getString(R.string.psrelay_stream_menu_end_sub, prompts.confirm), R.drawable.psr_menu_power, R.drawable.psr_menu_circle_end))

	val adapter: BaseAdapter = object : BaseAdapter()
	{
		override fun getCount() = items.size
		override fun getItem(position: Int): Any = items[position]
		override fun getItemId(position: Int) = position.toLong()
		override fun getView(position: Int, convertView: View?, parent: ViewGroup): View
		{
			val v = convertView ?: LayoutInflater.from(parent.context).inflate(R.layout.item_stream_menu, parent, false)
			val item = items[position]
			v.findViewById<TextView>(R.id.label).text = item.label
			v.findViewById<TextView>(R.id.sub).text = item.sub
			val icon = v.findViewById<ImageView>(R.id.icon)
			icon.setImageResource(item.icon)
			icon.setBackgroundResource(item.circle)
			return v
		}
	}

	private var endArmed = false

	fun choose(position: Int): Choice = when(position)
	{
		0 -> Choice.BACK_TO_GAME
		1 -> Choice.RECONNECT
		else -> if(endArmed) Choice.END_STREAM else {
			endArmed = true
			items[2].label = endAgain
			items[2].sub = endAgainSub
			adapter.notifyDataSetChanged()
			Choice.ARMED
		}
	}
}
