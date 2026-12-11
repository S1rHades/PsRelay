// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.os.Handler
import android.os.Looper
import android.util.Log
import com.metallic.chiaki.home.GameLibrary
import com.metallic.chiaki.lib.ControllerState
import com.metallic.chiaki.session.StreamInput
import org.json.JSONObject

/**
 * PSRelay v2.3: opening the game picked on the home screen's row, a port of
 * psrelay/core/launch.py. Remote Play has no "start this game" command, so
 * once the picture is up PSRelay presses buttons on the console's home
 * screen, only where it can be sure of that screen: the console was in rest
 * mode and PSRelay woke it. The last-played game gets one Cross; any other
 * gets Right presses up to it and stops there. Anything else: a note only.
 * Any button on the controller hands control back at once.
 */
class LaunchAssist(private val game: JSONObject, private val input: StreamInput, private val note: (String) -> Unit)
{
	companion object
	{
		private const val SETTLE_MS = 6000L
		private const val STEP_MS = 450L
		private const val PRESS_MS = 120L

		data class Plan(val presses: List<UInt>, val before: String, val after: String, val why: String)

		fun plan(name: String, homePos: Int?, woke: Boolean?, running: String): Plan
		{
			if(running.isNotEmpty() && GameLibrary.norm(running) == GameLibrary.norm(name))
				return Plan(listOf(), "$name is already running.", "", "already running")
			if(running.isNotEmpty())
				return Plan(listOf(), "$running is running on the console. To switch to $name, close it from the console's home screen first.", "", "another game running")
			if(woke != true)
				return Plan(listOf(), "To open $name, pick it on the console's home screen.", "", if(woke == false) "console was already on" else "state unknown through PSN")
			if(homePos == 0)
				return Plan(listOf(ControllerState.BUTTON_CROSS), "Opening $name. Press any button to take over.", "", "last played: Cross")
			if(homePos != null && homePos in 1..7)
				return Plan(List(homePos) { ControllerState.BUTTON_DPAD_RIGHT }, "Moving to $name. Press any button to take over.",
					"$name should be highlighted. Press Cross to start it.", "moved right x$homePos")
			return Plan(listOf(), "$name is further back: open the Game Library on the console's home screen.", "", "not in the recent row")
		}
	}

	private val handler = Handler(Looper.getMainLooper())
	@Volatile private var takenOver = false
	private var started = false

	fun onFirstPicture()
	{
		if(started) return
		started = true
		val name = game.optString("name")
		val p = plan(name, if(game.isNull("home_pos")) null else game.optInt("home_pos"),
			if(game.isNull("woke") || !game.has("woke")) null else game.optBoolean("woke"), game.optString("running"))
		Log.i("PSRelay", "Launch: ${p.why}")
		if(p.presses.isEmpty())
		{
			note(p.before)
			return
		}
		input.onTakeover = { takenOver = true; Log.i("PSRelay", "Launch: you took over, stopped") }
		input.assistWatch = true
		var t = SETTLE_MS
		handler.postDelayed({ if(!takenOver) note(p.before) }, t)
		p.presses.forEach { b ->
			handler.postDelayed({ if(!takenOver) input.assistPress(b, true) }, t)
			handler.postDelayed({ input.assistPress(b, false) }, t + PRESS_MS)
			t += STEP_MS
		}
		handler.postDelayed({
			input.assistWatch = false
			if(!takenOver && p.after.isNotEmpty()) note(p.after)
		}, t + 200)
	}

	fun cancel()
	{
		takenOver = true
		handler.removeCallbacksAndMessages(null)
		input.assistPress(0U, false)
		input.assistWatch = false
	}
}
