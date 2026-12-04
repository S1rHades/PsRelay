// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.content.Context
import android.view.InputDevice
import android.widget.ArrayAdapter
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
 * PSRelay: the in-stream menu, as on Windows: Back to game, Reconnect, and
 * End stream, which needs a second press (v1.59) so a stray press can't end it.
 */
class StreamMenu(context: Context, prompts: ButtonPrompts)
{
	companion object
	{
		const val HOLD_MS = 600L
	}

	enum class Choice { BACK_TO_GAME, RECONNECT, END_STREAM, ARMED }

	private val labels = mutableListOf(
		context.getString(R.string.psrelay_stream_menu_back_to_game),
		context.getString(R.string.psrelay_stream_menu_reconnect),
		context.getString(R.string.psrelay_stream_menu_end))
	private val endAgain = context.getString(R.string.psrelay_stream_menu_end_again, prompts.confirm)
	private val backHint = context.getString(R.string.psrelay_stream_menu_back_hint, prompts.back)

	val adapter = ArrayAdapter(context, android.R.layout.simple_list_item_1, labels).also {
		labels[0] = labels[0] + "    " + backHint
	}

	private var endArmed = false

	fun choose(position: Int): Choice = when(position)
	{
		0 -> Choice.BACK_TO_GAME
		1 -> Choice.RECONNECT
		else -> if(endArmed) Choice.END_STREAM else {
			endArmed = true
			labels[2] = endAgain
			adapter.notifyDataSetChanged()
			Choice.ARMED
		}
	}
}
