// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.stream

import android.animation.Animator
import android.animation.AnimatorListenerAdapter
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Matrix
import android.os.*
import android.view.*
import android.widget.EditText
import androidx.activity.addCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.IntentCompat
import androidx.lifecycle.lifecycleScope
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.core.view.isGone
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.lifecycle.*
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.metallic.chiaki.home.AutoBitrate
import com.metallic.chiaki.R
import com.metallic.chiaki.common.Preferences
import com.metallic.chiaki.common.ext.viewModelFactory
import com.metallic.chiaki.databinding.ActivityStreamBinding
import com.metallic.chiaki.lib.ConnectInfo
import com.metallic.chiaki.lib.ConnectVideoProfile
import com.metallic.chiaki.session.*
import com.metallic.chiaki.touchcontrols.DefaultTouchControlsFragment
import com.metallic.chiaki.touchcontrols.TouchControlsFragment
import com.metallic.chiaki.touchcontrols.TouchpadOnlyFragment
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlin.math.min

private sealed class DialogContents
private object StreamQuitDialog: DialogContents()
private object CreateErrorDialog: DialogContents()
private object PinRequestDialog: DialogContents()

class StreamActivity : AppCompatActivity()
{
	companion object
	{
		const val EXTRA_CONNECT_INFO = "connect_info"
		// PSRelay: what the home screen hears back (HomeActivity).
		const val RESULT_FAILED = RESULT_FIRST_USER
		const val EXTRA_REASON = "reason"
		const val EXTRA_BY = "ended_by" // v1.93: who ended the stream
		const val EXTRA_PLAYED = "played"
		// PSRelay v1.69: a drop or the stream menu's Reconnect goes back to the
		// home screen, which shows the reconnecting screen and connects again.
		const val RESULT_RECONNECT = RESULT_FIRST_USER + 1
		const val EXTRA_PLAYED_S = "played_s"
		const val EXTRA_CONNECT_S = "connect_s" // v1.97: screen opened -> stream connected
		const val EXTRA_UNREPAIRED = "unrepaired"
		const val EXTRA_DROP = "drop"
		const val EXTRA_MEASURED_KBPS = "measured_kbps"
		const val EXTRA_GRADUAL = "gradual"
		const val EXTRA_FIT = "fit"
		const val EXTRA_PICTURE = "picture"
		// PSRelay v1.71: the auto refresh (TargetRecovery). The home screen says
		// when the next one may happen (elapsedRealtime ms; Long.MAX_VALUE: no
		// more this stream) and hears back that a reconnect was one.
		const val EXTRA_REFRESH_NOT_BEFORE = "refresh_not_before"
		const val EXTRA_REFRESH = "refresh"
		const val REFRESH_REASON = "Restoring the picture: your PS5 kept its bitrate low after a network hiccup"
		private const val RECOVERY_TICK_MS = 5000L
		private const val AWAY_GRACE_MS = 60_000L // v2.28: Home, or PS on a SHIELD: how long the stream waits for you
		private const val HIDE_UI_TIMEOUT_MS = 2000L
		/** v2.32: the display mode the last stream asked for (0: none). The home screen keeps it while it reconnects. */
		var screenModeId = 0
			private set
		/** v2.40: the sleep timer, in minutes (0: off), and when it ends the stream (elapsedRealtime). Here, so it
		 *  goes on through a reconnect; a stream the user starts begins without one (PsrApi.connect). */
		@Volatile var sleepMin = 0
			private set
		private var sleepAt = 0L
		fun setSleep(minutes: Int)
		{
			sleepMin = minutes
			sleepAt = android.os.SystemClock.elapsedRealtime() + minutes * 60_000L
		}
		private const val SLEEP_ASKS_MS = 60_000L
		private const val CAPTURE_TRIES = 5
		private const val CAPTURE_RETRY_MS = 500L
		private const val REST_WAIT_MS = 1500L // "End and rest": time for the PS5 to hear it before the stream closes
	}

	private lateinit var viewModel: StreamViewModel
	private lateinit var binding: ActivityStreamBinding
	private lateinit var insetsController: WindowInsetsControllerCompat

	private val uiVisibilityHandler = Handler(Looper.getMainLooper())

	/** v2.41: the language chosen in PSRelay's Settings, whatever the TV's own is (values-fr, -de, -ar; ar-DZ writes 0 to 9). */
	override fun attachBaseContext(base: android.content.Context)
	{
		val code = try { org.json.JSONObject(java.io.File(base.filesDir, "psrelay-config.json").readText()).optString("language") } catch(e: Exception) { "" }
		val tag = when(code) { "fr", "de" -> code; "ar" -> "ar-DZ"; else -> "en" }
		val config = android.content.res.Configuration(base.resources.configuration)
		config.setLocale(java.util.Locale.forLanguageTag(tag))
		super.attachBaseContext(base.createConfigurationContext(config))
	}

	private val fromRight get() = resources.configuration.layoutDirection == View.LAYOUT_DIRECTION_RTL

	override fun onCreate(savedInstanceState: Bundle?)
	{
		super.onCreate(savedInstanceState)
		createdAt = android.os.SystemClock.elapsedRealtime()
		com.metallic.chiaki.common.LogUpload.streams++ // v1.87: no logs upload while a stream runs
		countedStream = true

		com.metallic.chiaki.common.CaBundle.install(this) // PSN's HTTPS (v1.66)
		val connectInfo = IntentCompat.getParcelableExtra(intent, EXTRA_CONNECT_INFO, ConnectInfo::class.java)
		if(connectInfo == null)
		{
			finish()
			return
		}

		val picture = IntentCompat.getParcelableExtra(intent, EXTRA_PICTURE, PictureSettings::class.java) ?: PictureSettings()
		viewModel = ViewModelProvider(this, viewModelFactory {
			StreamViewModel(application, connectInfo, picture)
		})[StreamViewModel::class.java]

		viewModel.input.observe(this)

		// PSRelay: Back (gesture or remote) opens the stream menu instead of ending the stream.
		onBackPressedDispatcher.addCallback(this) { showStreamMenu() }

		binding = ActivityStreamBinding.inflate(layoutInflater)
		binding.hud.still = stillMenus
		// The game and the on-screen controls stay the way round they are in every language; only the words turn.
		binding.root.layoutDirection = View.LAYOUT_DIRECTION_LTR
		if(fromRight) binding.hud.layoutDirection = View.LAYOUT_DIRECTION_RTL
		setContentView(binding.root)

		// PSRelay v1.66: a TV has no touch screen: no on-screen controls and no
		// touch overlay over the stream, only the picture.
		if(noTouch)
		{
			viewModel.setOnScreenControlsEnabled(false)
			viewModel.setTouchpadOnlyEnabled(false)
			binding.overlay.isGone = true
		}

		WindowCompat.setDecorFitsSystemWindows(window, false)
		insetsController = WindowCompat.getInsetsController(window, window.decorView)
		insetsController.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE

		ViewCompat.setOnApplyWindowInsetsListener(window.decorView) { _, insets ->
			val systemBars = insets.isVisible(WindowInsetsCompat.Type.systemBars())
			if(systemBars)
				showOverlay()
			else
				hideOverlay()
			insets
		}

		viewModel.onScreenControlsEnabled.observe(this, Observer {
			if(binding.onScreenControlsSwitch.isChecked != it)
				binding.onScreenControlsSwitch.isChecked = it
			if(binding.onScreenControlsSwitch.isChecked)
				binding.touchpadOnlySwitch.isChecked = false
		})
		binding.onScreenControlsSwitch.setOnCheckedChangeListener { _, isChecked ->
			viewModel.setOnScreenControlsEnabled(isChecked)
			showOverlay()
		}

		viewModel.touchpadOnlyEnabled.observe(this, Observer {
			if(binding.touchpadOnlySwitch.isChecked != it)
				binding.touchpadOnlySwitch.isChecked = it
			if(binding.touchpadOnlySwitch.isChecked)
				binding.onScreenControlsSwitch.isChecked = false
		})
		binding.touchpadOnlySwitch.setOnCheckedChangeListener { _, isChecked ->
			viewModel.setTouchpadOnlyEnabled(isChecked)
			showOverlay()
		}

		// PSRelay: Settings → Picture fit, from the home screen.
		if(intent.getStringExtra(EXTRA_FIT) == "stretch")
			binding.displayModeToggle.check(R.id.display_mode_stretch_button)
		binding.displayModeToggle.addOnButtonCheckedListener { _, _, _ ->
			adjustStreamViewAspect()
			showOverlay()
		}

		matchRefreshRate(connectInfo.videoProfile.maxFPS)
		//viewModel.session.attachToTextureView(textureView)
		viewModel.session.attachToSurfaceView(binding.surfaceView, createFsr(picture, connectInfo))
		viewModel.session.state.observe(this, Observer { this.stateChanged(it) })
		viewModel.session.cantDisplay.observe(this, Observer {
			if(it)
				binding.hud.card(R.drawable.psr_ps5_off, getString(R.string.psrelay_hud_hidden), getString(R.string.psrelay_hud_hidden_sub), 0L)
			else
				binding.hud.hideCard()
		})
		adjustStreamViewAspect()

		if(Preferences(this).rumbleEnabled)
		{
			val vibrator = getSystemService(VIBRATOR_SERVICE) as Vibrator
			viewModel.session.rumbleState.observe(this, Observer {
				val amplitude = min(255, (it.left.toInt() + it.right.toInt()) / 2)
				vibrator.cancel()
				if(amplitude == 0)
					return@Observer
				if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
					vibrator.vibrate(VibrationEffect.createOneShot(1000, amplitude))
				else
					vibrator.vibrate(1000)
			})
		}
	}

	private var controlsJob: Job? = null

	override fun onAttachFragment(fragment: Fragment)
	{
		super.onAttachFragment(fragment)
		if(fragment is TouchControlsFragment)
		{
			controlsJob?.cancel()
			controlsJob = fragment.controllerState
				.onEach { viewModel.input.touchControllerState = it }
				.launchIn(lifecycleScope)
			fragment.onScreenControlsEnabled = viewModel.onScreenControlsEnabled
			if(fragment is TouchpadOnlyFragment)
				fragment.touchpadOnlyEnabled = viewModel.touchpadOnlyEnabled
		}
	}

	override fun onResume()
	{
		super.onResume()
		hideSystemUI()
		uiVisibilityHandler.removeCallbacks(endAway)
		// The handler's clock stops while the TV sleeps: after a longer sleep the
		// PS5 is long gone, so connect again instead of showing a dead picture.
		val awayMs = if(leftAt == 0L) 0L else android.os.SystemClock.elapsedRealtime() - leftAt
		if(awayMs >= AWAY_GRACE_MS)
		{
			endAwayStream() // onPause closes the session
			return
		}
		leftAt = 0L
		val kept = viewModel.session.session != null
		viewModel.session.resume()
		if(kept)
		{
			if(played)
				watchSleep()
			android.util.Log.i("PSRelay", "back in the stream after %.1f s away: same session".format(awayMs / 1000.0))
			if(recovery != null)
			{
				uiVisibilityHandler.removeCallbacks(recoveryTick) // connected while away: already started
				uiVisibilityHandler.postDelayed(recoveryTick, RECOVERY_TICK_MS)
			}
		}
	}

	// PSRelay v2.28: leaving the app (Home, which is also the PS button on a
	// SHIELD) used to end the session, and coming back through PSN took a whole
	// new connection. Now it's kept for AWAY_GRACE_MS, silent and with nothing
	// pressed; the picture stops with the surface and starts again with it.
	private var leftAt = 0L
	private val endAway = Runnable {
		endAwayStream()
		viewModel.session.shutdown()
	}

	// This screen closes too: closing only the session would tell it, a moment
	// later, that the PS5 had ended the stream. The home screen connects again
	// when you're back.
	private fun endAwayStream()
	{
		endBy = "app: away ${AWAY_GRACE_MS / 1000} s"
		reconnect(false, "You were away for more than ${AWAY_GRACE_MS / 1000} seconds")
	}

	override fun onStop()
	{
		super.onStop()
		// Again: a stick still held can send a last value after onPause.
		if(::viewModel.isInitialized)
			viewModel.input.releaseAll()
	}

	override fun onPause()
	{
		super.onPause()
		uiVisibilityHandler.removeCallbacks(recoveryTick)
		uiVisibilityHandler.removeCallbacks(openMenuRunnable)
		uiVisibilityHandler.removeCallbacks(sleepAsks)
		if(isFinishing)
		{
			viewModel.session.shutdown()
			return
		}
		viewModel.session.leave()
		leftAt = android.os.SystemClock.elapsedRealtime()
		uiVisibilityHandler.postDelayed(endAway, AWAY_GRACE_MS)
	}

	// PSRelay v1.71: the auto refresh. Every 5 s while the stream plays (a few
	// numbers read from libchiaki, nothing else), as Windows reads STATS.
	private var recovery: TargetRecovery? = null
	private val liveHistory = StreamHistory()
	private var refreshWaitLogged = false
	private var refreshCheck: java.util.concurrent.FutureTask<Double?>? = null // v1.86: the internet check before a refresh
	private val recoveryTick: Runnable = object: Runnable {
		override fun run()
		{
			val r = recovery ?: return
			val b = viewModel.session.bitrate()
			val shown = viewModel.session.counters()
			liveHistory.push(b[0], b[1], b[3], shown[2], shown[1], android.os.SystemClock.elapsedRealtime()) // v2.2: the stream menu's tiles
			paintHud()
			// v1.86, as on Windows: the refresh only on a clean internet line (7 Dec
			// 21:24 a refresh on a line losing packets cost 36 s without a picture).
			refreshCheck?.let { c ->
				if(c.isDone)
				{
					refreshCheck = null
					val pct = try { c.get() } catch(e: Exception) { null }
					if(com.metallic.chiaki.home.LineCheck.lossy(pct))
					{
						android.util.Log.i("PSRelay", "PS5 target still low, but this TV's internet is losing $pct% of its packets: not refreshing now")
						r.retryLater()
					}
					else
					{
						android.util.Log.i("PSRelay", "PS5 target ${b[0]} kbps of ${r.askedKbps} asked, network clean for ${r.lowS.toInt()} s: refreshing the stream to restore it")
						endRefresh = true
						reconnect(false, REFRESH_REASON)
						return
					}
				}
			}
			if(r.feed(b[0].toInt(), b[1] / 1000.0, b[2], b[3] / 1000.0))
			{
				val notBefore = intent.getLongExtra(EXTRA_REFRESH_NOT_BEFORE, 0L)
				if(android.os.SystemClock.elapsedRealtime() >= notBefore)
				{
					if(refreshCheck == null)
						refreshCheck = java.util.concurrent.FutureTask { com.metallic.chiaki.home.LineCheck.measure() }.also { Thread(it, "psrelay-linecheck").start() }
					uiVisibilityHandler.postDelayed(this, RECOVERY_TICK_MS)
					return
				}
				if(!refreshWaitLogged)
					android.util.Log.i("PSRelay", "PS5 target still low, but PSRelay refreshed this stream recently or ${TargetRecovery.MAX_REFRESHES} times: not again")
				refreshWaitLogged = true
			}
			uiVisibilityHandler.postDelayed(this, RECOVERY_TICK_MS)
		}
	}

	// v2.40: the numbers, the edge of light and the controller's battery, on the
	// same 5 s tick: between ticks nothing over the picture is drawn again.
	private fun paintHud()
	{
		binding.hud.numbers(if(viewModel.preferences.streamOverlay) liveHistory else null)
		binding.hud.weak(liveHistory.weak)
		if(++batteryTicks % 12 == 1)
			checkBattery()
	}

	private var batteryTicks = 0
	private var batterySaid = 0

	/** Only from Android 12 on: before it, Android doesn't tell apps a controller's battery. */
	private fun checkBattery()
	{
		if(Build.VERSION.SDK_INT < Build.VERSION_CODES.S)
			return
		val (pct, name) = InputDevice.getDeviceIds().toList().mapNotNull { InputDevice.getDevice(it) }
			.filter { !it.isVirtual && ButtonPrompts.isPad(it.sources) }
			.mapNotNull { d -> d.batteryState.let { b -> if(b.isPresent && b.status == android.hardware.BatteryState.STATUS_DISCHARGING && !b.capacity.isNaN()) Math.round(b.capacity * 100) to d.name else null } }
			.minByOrNull { it.first } ?: return
		val step = StreamHud.batteryStep(pct)
		if(step > batterySaid)
			binding.hud.card(R.drawable.psr_pad, getString(if(step == 2) R.string.psrelay_hud_battery_empty else R.string.psrelay_hud_battery_low),
				getString(R.string.psrelay_hud_battery_sub, name, pct), 6000L)
		batterySaid = step // charged in between: said again next time
	}

	/** The first stream: how to open the stream menu, once, for 8 s. */
	private fun sayHold()
	{
		if(viewModel.preferences.holdSeen)
			return
		viewModel.preferences.holdSeen = true
		val pad = InputDevice.getDeviceIds().toList().mapNotNull { InputDevice.getDevice(it) }.firstOrNull { !it.isVirtual && ButtonPrompts.isPad(it.sources) }
		val p = pad?.let { ButtonPrompts.forDevice(it) } ?: ButtonPrompts.REMOTE
		binding.hud.card(R.drawable.psr_pad, getString(if(p == ButtonPrompts.REMOTE) R.string.psrelay_hud_press else R.string.psrelay_hud_hold, p.menu),
			getString(R.string.psrelay_hud_hold_sub), 8000L)
	}

	// ---- the sleep timer (v2.40), as on Windows: it asks "Still playing?" in its
	// last minute, and ends the stream when nobody answers.
	private val sleepAsks = Runnable { askSleep() }

	private fun watchSleep()
	{
		uiVisibilityHandler.removeCallbacks(sleepAsks)
		if(sleepMin > 0)
			uiVisibilityHandler.postDelayed(sleepAsks, (sleepAt - SLEEP_ASKS_MS - android.os.SystemClock.elapsedRealtime()).coerceAtLeast(0L))
	}

	private fun sleepLeftMin() = ((sleepAt - android.os.SystemClock.elapsedRealtime() + 59_999L) / 60_000L).toInt().coerceAtLeast(1)

	private fun askSleep()
	{
		if(isFinishing || sleepMin == 0)
			return
		streamMenu?.dismiss()
		// Late (the TV slept, or a long reconnect): the whole minute to answer still.
		sleepAt = maxOf(sleepAt, android.os.SystemClock.elapsedRealtime() + SLEEP_ASKS_MS)
		askEnd(true)
	}

	private fun startRecoveryWatch()
	{
		val asked = viewModel.session.connectInfo.videoProfile.bitrate
		recovery = TargetRecovery(asked) // a fresh session starts at the asked rate again
		liveHistory.clear()
		uiVisibilityHandler.removeCallbacks(recoveryTick)
		uiVisibilityHandler.postDelayed(recoveryTick, RECOVERY_TICK_MS)
	}

	// PSRelay v1.67: Settings → Sharpening & scaling → FSR 1.0. The SurfaceView's
	// buffer is the TV's real resolution (e.g. 4K, while Android draws its menus
	// at 1080p), so FSR's EASU does the upscaling, as on Windows.
	private var fsr: FsrRenderer? = null

	private fun createFsr(picture: PictureSettings, info: ConnectInfo): FsrRenderer?
	{
		if(!picture.fsr)
			return null
		val profile = info.videoProfile
		if(profile.codec == com.metallic.chiaki.lib.Codec.CODEC_H265_HDR)
		{
			android.util.Log.i("PSRelay", "PSRelay FSR 1.0: off for HDR (it would lose the HDR picture)")
			return null
		}
		@Suppress("DEPRECATION")
		val mode = windowManager.defaultDisplay.mode
		val (w, h) = FsrRenderer.outputSize(profile.width, profile.height, mode.physicalWidth, mode.physicalHeight, picture.upscaleTo)
		binding.surfaceView.holder.setFixedSize(w, h)
		return FsrRenderer(profile.width, profile.height, picture.fsrSharpness, picture.fsrDenoise, profile.maxFPS) {
			runOnUiThread { android.widget.Toast.makeText(this, R.string.psrelay_fsr_too_slow, android.widget.Toast.LENGTH_LONG).show() }
		}.also { fsr = it }
	}

	// PSRelay v2.32: a TV at 50 Hz (or 24, 25...) can't show 30 or 60 fps evenly,
	// so this screen asks for a rate that can. Android changes it while this
	// screen connects, and puts the TV's own rate back when it closes. Surface
	// .setFrameRate wouldn't do: on Android 11 (the SHIELD) it only makes changes
	// that don't blank the screen, and over HDMI they all do.
	private fun matchRefreshRate(fps: Int)
	{
		screenModeId = 0
		@Suppress("DEPRECATION")
		val display = windowManager.defaultDisplay
		fun Display.Mode.toScreenMode() = ScreenMode(modeId, physicalWidth, physicalHeight, refreshRate)
		val current = display.mode.toScreenMode()
		var modes = display.supportedModes.map { it.toScreenMode() }
		if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.S)
		{
			// Android 12+ has a setting for this, Match content frame rate:
			// Always, only when the screen doesn't blank, or Never.
			val seamless = display.mode.alternativeRefreshRates
			modes = when(getSystemService(android.hardware.display.DisplayManager::class.java).matchContentFrameRateUserPreference)
			{
				android.hardware.display.DisplayManager.MATCH_CONTENT_FRAMERATE_ALWAYS -> modes
				android.hardware.display.DisplayManager.MATCH_CONTENT_FRAMERATE_NEVER -> listOf(current)
				else -> modes.filter { it.id == current.id || seamless.any { hz -> hz == it.hz } }
			}
		}
		val mode = RefreshRate.pick(modes, current, fps)
		android.util.Log.i("PSRelay", "PSRelay screen: %dx%d at %.2f Hz, stream %d fps: %s (may use %s Hz)".format(
			current.width, current.height, current.hz, fps,
			if(mode == null) "no even refresh rate it may use" else if(mode.id == current.id) "even, kept" else "asking for %.2f Hz".format(mode.hz),
			modes.filter { it.width == current.width && it.height == current.height }.joinToString { "%.2f".format(it.hz) }))
		// Also when it's kept: after a reconnect the TV may still be on its way
		// back to its own rate.
		if(mode != null)
		{
			screenModeId = mode.id
			window.attributes = window.attributes.also { it.preferredDisplayModeId = mode.id }
		}
	}

	@Suppress("DEPRECATION")
	private fun screenHz() = windowManager.defaultDisplay.mode.refreshRate

	override fun onDestroy()
	{
		super.onDestroy()
		if(countedStream) { countedStream = false; com.metallic.chiaki.common.LogUpload.streams-- } // v1.87: logs may upload again
		fsr?.release()
		fsr = null
		uiVisibilityHandler.removeCallbacks(openMenuRunnable)
		uiVisibilityHandler.removeCallbacks(recoveryTick)
		uiVisibilityHandler.removeCallbacks(endAway)
		uiVisibilityHandler.removeCallbacks(sleepAsks)
		streamMenu?.dismiss()
		controlsJob?.cancel()
	}

	private var countedStream = false
	private var endReconnect = false
	private var endDrop = false
	private var endReason: String? = null
	private var endRefresh = false
	private var playStart = 0L
	private var createdAt = 0L
	// v1.93: who ended the stream, for the log and the uploaded summary (as the
	// Windows app's "Stream stopped: ..." and the engine's END line).
	private var endBy = ""

	/** Back to the home screen to connect again: its reconnecting screen shows meanwhile. */
	private fun reconnect(drop: Boolean, reason: String? = null)
	{
		endReconnect = true
		endDrop = drop
		endReason = reason
		if(endBy.isEmpty())
			endBy = when { drop -> "drop: ${reason ?: "connection lost"}"; reason == REFRESH_REASON -> "app: auto refresh"; else -> "user: Reconnect" }
		finish()
	}

	// Every way out of a stream that played reports how it went (auto bitrate).
	override fun finish()
	{
		com.metallic.chiaki.common.LogUpload.streamEnded(this)
		android.util.Log.i("PSRelay", "Stream ended: ${endBy.ifEmpty { "unknown" }}${if(played) "" else " (before the first picture)"}")
		if(played && ::viewModel.isInitialized)
		{
			val c = viewModel.session.counters()
			// v2.28: time away isn't time played (auto bitrate steps up on it).
			val until = if(leftAt != 0L) maxOf(leftAt, playStart) else android.os.SystemClock.elapsedRealtime()
			val playedS = (until - playStart) / 1000.0
			setResult(if(endReconnect) RESULT_RECONNECT else RESULT_OK, Intent()
				.putExtra(EXTRA_PLAYED, true).putExtra(EXTRA_PLAYED_S, playedS).putExtra(EXTRA_UNREPAIRED, c[0])
				.putExtra(EXTRA_CONNECT_S, (playStart - createdAt) / 1000.0)
				.putExtra(EXTRA_MEASURED_KBPS, if(c.size > 3) c[3] else 0L)
				.putExtra(EXTRA_GRADUAL, c.size <= 5 || AutoBitrate.gradualLoss(c[4].toInt(), c[5].toInt()))
				.putExtra(EXTRA_DROP, endDrop).putExtra(EXTRA_REASON, endReason).putExtra(EXTRA_REFRESH, endRefresh)
				.putExtra(EXTRA_BY, endBy))
		}
		super.finish()
	}

	private val hideSystemUIRunnable = Runnable { hideSystemUI() }

	private val noTouch by lazy { !packageManager.hasSystemFeature(android.content.pm.PackageManager.FEATURE_TOUCHSCREEN) }

	private fun showOverlay()
	{
		if(noTouch)
			return

		binding.overlay.isVisible = true
		binding.overlay.animate()
			.alpha(1.0f)
			.setListener(object: AnimatorListenerAdapter()
			{
				override fun onAnimationEnd(animation: Animator)
				{
					binding.overlay.alpha = 1.0f
				}
			})
		uiVisibilityHandler.removeCallbacks(hideSystemUIRunnable)
		uiVisibilityHandler.postDelayed(hideSystemUIRunnable, HIDE_UI_TIMEOUT_MS)
	}

	private fun hideOverlay()
	{
		binding.overlay.animate()
			.alpha(0.0f)
			.setListener(object: AnimatorListenerAdapter()
			{
				override fun onAnimationEnd(animation: Animator)
				{
					binding.overlay.isGone = true
				}
			})
	}

	override fun onWindowFocusChanged(hasFocus: Boolean)
	{
		super.onWindowFocusChanged(hasFocus)
		if(hasFocus)
			hideSystemUI()
		if(!noTouch || !::viewModel.isInitialized)
			return
		uiVisibilityHandler.removeCallbacks(captureTouchpad)
		captureTries = 0
		if(hasFocus)
			captureTouchpad.run()
		else
			viewModel.input.releaseTouchpad()
	}

	// PSRelay v2.52: Android makes a controller's touchpad a mouse and keeps the
	// fingers to itself, unless the window in front captures the pointer. It lets
	// go by itself when a menu or another app comes up. Android can refuse a
	// window that has only just come to the front, so ask again a little later.
	private var captureTries = 0
	private val captureTouchpad: Runnable = object: Runnable {
		override fun run()
		{
			val view = window.decorView
			if(Build.VERSION.SDK_INT < Build.VERSION_CODES.O || !view.hasWindowFocus() || view.hasPointerCapture())
			{
				captureTries = 0
				return
			}
			if(captureTries++ >= CAPTURE_TRIES)
			{
				captureTries = 0
				android.util.Log.w("PSRelay", "touchpad: Android didn't give the stream the touchpad, swipes won't reach the PS5")
				return
			}
			view.requestPointerCapture()
			uiVisibilityHandler.postDelayed(this, CAPTURE_RETRY_MS)
		}
	}

	override fun onPointerCaptureChanged(hasCapture: Boolean)
	{
		super.onPointerCaptureChanged(hasCapture)
		if(!hasCapture || !keyLog.first(-1, -1, -1))
			return
		// Once per stream: whether this TV shows apps the controller's touchpad at all.
		val pads = InputDevice.getDeviceIds().toList().mapNotNull { InputDevice.getDevice(it) }
			.filter { !it.isVirtual && (it.supportsSource(InputDevice.SOURCE_TOUCHPAD) || it.supportsSource(InputDevice.SOURCE_MOUSE)) }
		android.util.Log.i("PSRelay", "touchpad: captured, pointer devices: " +
			pads.joinToString { "\"${it.name}\" vendor=0x%04x sources=0x%x".format(it.vendorId, it.sources) }.ifEmpty { "none" })
	}

	// Captured events come here first, whatever has the focus.
	override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean
	{
		if(!::viewModel.isInitialized || !viewModel.input.onTouchpadEvent(event))
			return super.dispatchGenericMotionEvent(event)
		if(keyLog.first(event.deviceId, -1, 0))
			android.util.Log.i("PSRelay", "touchpad: finger at %.0f, %.0f from \"%s\" -> the PS5's touchpad".format(event.x, event.y, event.device?.name ?: "unknown"))
		return true
	}

	private fun hideSystemUI()
	{
		insetsController.hide(WindowInsetsCompat.Type.systemBars())
	}

	private var dialogContents: DialogContents? = null
	private var dialog: AlertDialog? = null
		set(value)
		{
			field = value
			if(value == null)
				dialogContents = null
		}

	private var played = false

	/** PSRelay: a stream that never started goes back to the home screen, which says why (as on Windows). */
	private fun failToHome(reason: String)
	{
		if(endBy.isEmpty()) endBy = "failed: $reason"
		setResult(RESULT_FAILED, Intent().putExtra(EXTRA_REASON, reason).putExtra(EXTRA_PLAYED, false))
		finish()
	}

	private fun stateChanged(state: StreamState)
	{
		binding.progressBar.visibility = if(state == StreamStateConnecting) View.VISIBLE else View.GONE
		if(state == StreamStateConnected && !played)
		{
			played = true
			playStart = android.os.SystemClock.elapsedRealtime()
			android.util.Log.i("PSRelay", "Connected after %.1f s, screen at %.2f Hz".format((playStart - createdAt) / 1000.0, screenHz()))
			setResult(RESULT_OK, Intent().putExtra(EXTRA_PLAYED, true))
		}
		if(state == StreamStateConnected)
		{
			startRecoveryWatch()
			binding.hud.numbers(if(viewModel.preferences.streamOverlay) liveHistory else null)
			watchSleep()
			sayHold()
		}

		when(state)
		{
			is StreamStateQuit ->
			{
				if(dialogContents != StreamQuitDialog)
				{
					if(resting)
						finish()
					else if(state.reason.isError && !played)
						failToHome(if(viewModel.session.cantDisplay.value == true) getString(R.string.psrelay_cant_display) else state.reasonString ?: state.reason.toString())
					else if(state.reason.isError)
					{
						// v1.69: a drop mid-stream reconnects by itself, with the home
						// screen's reconnecting screen (as on Windows), instead of a dialog
						// over a black picture.
						dialog?.dismiss()
						dialogContents = StreamQuitDialog
						reconnect(true, state.reasonString ?: state.reason.toString())
					}
					else
					{
						// Not an error: the PS5 ended it (rest mode, off), or this app did.
						if(endBy.isEmpty()) endBy = "ps5: ${state.reasonString ?: state.reason.toString()}"
						finish()
					}
				}
			}

			is StreamStateCreateError ->
			{
				if(!played)
					failToHome("Couldn't start the stream (${state.error.errorCode}).")
				else if(dialogContents != CreateErrorDialog)
				{
					dialog?.dismiss()
					val dialog = MaterialAlertDialogBuilder(this)
						.setMessage(getString(R.string.alert_message_session_create_error, state.error.errorCode.toString()))
						.setOnDismissListener {
							dialog = null
							finish()
						}
						.setNegativeButton(R.string.action_quit_session) { _, _ -> }
						.create()
					dialogContents = CreateErrorDialog
					dialog.show()
				}
			}

			is StreamStateLoginPinRequest ->
			{
				if(dialogContents != PinRequestDialog)
				{
					dialog?.dismiss()

					val view = layoutInflater.inflate(R.layout.dialog_login_pin, null)
					val pinEditText = view.findViewById<EditText>(R.id.pinEditText)

					val dialog = MaterialAlertDialogBuilder(this)
						.setMessage(
							if(state.pinIncorrect)
								R.string.alert_message_login_pin_request_incorrect
							else
								R.string.alert_message_login_pin_request)
						.setView(view)
						.setPositiveButton(R.string.action_login_pin_connect) { _, _ ->
							dialog = null
							viewModel.session.setLoginPin(pinEditText.text.toString())
						}
						.setOnCancelListener {
							dialog = null
							finish()
						}
						.setNegativeButton(R.string.action_quit_session) { _, _ ->
							dialog = null
							finish()
						}
						.create()
					dialogContents = PinRequestDialog
					dialog.show()
				}
			}
			else ->{}
		}
	}

	private fun adjustTextureViewAspect(textureView: TextureView)
	{
		val trans = TextureViewTransform(viewModel.session.connectInfo.videoProfile, textureView)
		val resolution = trans.resolutionFor(TransformMode.fromButton(binding.displayModeToggle.checkedButtonId))
		Matrix().also {
			textureView.getTransform(it)
			it.setScale(resolution.width / trans.viewWidth, resolution.height / trans.viewHeight)
			it.postTranslate((trans.viewWidth - resolution.width) * 0.5f, (trans.viewHeight - resolution.height) * 0.5f)
			textureView.setTransform(it)
		}
	}

	private fun adjustSurfaceViewAspect()
	{
		val videoProfile = viewModel.session.connectInfo.videoProfile
		binding.aspectRatioLayout.aspectRatio = videoProfile.width.toFloat() / videoProfile.height.toFloat()
		binding.aspectRatioLayout.mode = TransformMode.fromButton(binding.displayModeToggle.checkedButtonId)
	}

	private fun adjustStreamViewAspect() = adjustSurfaceViewAspect()

	// PSRelay: the in-stream menu. Hold Options (0.6 s, as on Windows) or press
	// Back on the Shield remote; a short Options press still reaches the PS5.
	private val openMenuRunnable = Runnable {
		// The PS5 shouldn't see Options held down while the menu is open.
		viewModel.input.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_BUTTON_START))
		showStreamMenu()
	}
	private var menuPrompts = ButtonPrompts.XBOX

	// PSRelay v2.19: the first press of each button in a stream goes to the
	// log (raw scan code, controller or remote, what PSRelay does with it), so
	// an uploaded TV log shows how this TV maps the controller.
	private val keyLog = KeyLog()

	private fun logButton(event: KeyEvent)
	{
		if(event.action != KeyEvent.ACTION_DOWN || event.repeatCount != 0 || !keyLog.first(event.deviceId, event.keyCode, event.scanCode))
			return
		val fromGamepad = event.source and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD
		val does = when(event.keyCode)
		{
			KeyEvent.KEYCODE_BACK -> if(ButtonMap.onShield(event) != null) "Create" else "opens the stream menu"
			KeyEvent.KEYCODE_BUTTON_SELECT -> if(ButtonMap.onShield(event) != null) "Touchpad" else viewModel.input.sendsFor(event.keyCode, event.device)
			KeyEvent.KEYCODE_BUTTON_START -> viewModel.input.sendsFor(event.keyCode, event.device) + " (hold opens the stream menu)"
			else -> viewModel.input.sendsFor(event.keyCode, event.device)
		}
		val d = event.device
		android.util.Log.i("PSRelay", KeyLog.line(KeyEvent.keyCodeToString(event.keyCode), event.keyCode, event.scanCode,
			d?.name ?: "unknown", d?.vendorId ?: 0, d?.productId ?: 0, fromGamepad, does))
	}

	override fun onUserLeaveHint()
	{
		super.onUserLeaveHint()
		// The Shield turns the PS button into Home, which no app sees as a key.
		android.util.Log.i("PSRelay", "left PSRelay during the stream (Home, the PS button on some TVs, or another app)")
		if(played && !isFinishing)
			android.widget.Toast.makeText(this, getString(R.string.psrelay_away_note, AWAY_GRACE_MS / 1000), android.widget.Toast.LENGTH_LONG).show()
	}

	override fun dispatchKeyEvent(event: KeyEvent): Boolean
	{
		logButton(event)
		event.device?.let { menuPrompts = ButtonPrompts.forDevice(it) }
		when(event.keyCode)
		{
			KeyEvent.KEYCODE_BUTTON_START -> {
				if(event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0)
					uiVisibilityHandler.postDelayed(openMenuRunnable, StreamMenu.HOLD_MS)
				else if(event.action == KeyEvent.ACTION_UP)
					uiVisibilityHandler.removeCallbacks(openMenuRunnable)
			}
			KeyEvent.KEYCODE_BACK -> if(ButtonMap.onShield(event) == null) {
				if(event.action == KeyEvent.ACTION_UP && !event.isCanceled)
					showStreamMenu()
				return true
			}
		}
		return viewModel.input.dispatchKeyEvent(event) || super.dispatchKeyEvent(event)
	}

	private var streamMenu: androidx.appcompat.app.AlertDialog? = null

	/** Settings, PSRelay, Reduce motion. Android's own "Remove animations" already turns these moves off. */
	private val stillMenus by lazy {
		try { org.json.JSONObject(java.io.File(filesDir, "psrelay-config.json").readText()).optBoolean("reduce_motion") } catch(e: Exception) { false }
	}

	/** v2.38, as on Windows: the menu slides in from its own edge, and the icon of the row you land on lifts. The game's picture is not touched. */
	private fun menuMoves(dialog: androidx.appcompat.app.AlertDialog)
	{
		dialog.window?.decorView?.let { v ->
			v.translationX = (if(fromRight) 48f else -48f) * resources.displayMetrics.density
			v.alpha = 0f
			v.animate().translationX(0f).alpha(1f).setDuration(200L).setInterpolator(android.view.animation.DecelerateInterpolator()).start()
		}
		dialog.listView.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener
		{
			override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long)
			{
				val icon = view?.findViewById<View>(R.id.icon) ?: return
				icon.animate().cancel()
				icon.scaleX = 0.8f
				icon.scaleY = 0.8f
				icon.animate().scaleX(1f).scaleY(1f).setDuration(160L).setInterpolator(android.view.animation.OvershootInterpolator()).start()
			}
			override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
		}
	}

	/** The stream menu and its questions are one panel: a title, then a list. */
	private fun menuPanel(header: View, rows: android.widget.BaseAdapter, width: Double, chosen: (androidx.appcompat.app.AlertDialog, Int) -> Unit): androidx.appcompat.app.AlertDialog
	{
		val dialog = MaterialAlertDialogBuilder(this).setCustomTitle(header).setAdapter(rows, null).create()
		dialog.setOnDismissListener { if(streamMenu === dialog) streamMenu = null }
		dialog.show()
		dialog.listView.setOnItemClickListener { _, _, position, _ -> chosen(dialog, position) }
		// v1.88: the Windows Control Center's look; v2.13: solid ink; v2.36: light blue focus outline.
		dialog.window?.setBackgroundDrawableResource(R.drawable.psr_menu_panel)
		// v2.13 (Night relay): a panel on the left, inside the 5% safe area, so the
		// game stays visible on the right.
		dialog.window?.let { w ->
			w.setLayout((resources.displayMetrics.widthPixels * width).toInt(), WindowManager.LayoutParams.WRAP_CONTENT)
			w.setGravity((if(fromRight) Gravity.RIGHT else Gravity.LEFT) or Gravity.CENTER_VERTICAL)
			w.attributes = w.attributes.also { it.x = (resources.displayMetrics.widthPixels * 0.05).toInt() }
			w.setDimAmount(0.35f)
		}
		dialog.listView.selector = androidx.core.content.ContextCompat.getDrawable(this, R.drawable.psr_menu_item_bg)
		dialog.listView.divider = null
		dialog.listView.setPadding(16, 8, 16, 16)
		dialog.listView.setSelection(0)
		dialog.listView.requestFocus()
		if(!stillMenus)
			menuMoves(dialog)
		streamMenu = dialog
		return dialog
	}

	private fun showStreamMenu()
	{
		if(streamMenu?.isShowing == true || dialog != null)
			return
		val prefs = viewModel.preferences
		val rows = StreamMenu.rows(this, menuPrompts, prefs.streamOverlay, sleepMin, sleepLeftMin())
		val title = viewModel.input.lastControllerName?.let { getString(R.string.psrelay_stream_menu_title_controller, it) } ?: getString(R.string.psrelay_stream_menu_title)
		val profile = viewModel.session.connectInfo.videoProfile
		// v2.2: the title, then the last minute in read-only tiles.
		menuPanel(StreamMenuStats.header(this, title, liveHistory, profile.maxFPS to profile.bitrate / 1000.0), rows, 0.6) { dialog, position ->
			when(rows.rows[position].id)
			{
				StreamMenu.Item.RESUME -> dialog.dismiss()
				StreamMenu.Item.RECONNECT -> { dialog.dismiss(); endBy = "user: stream menu Reconnect"; reconnect(false) }
				StreamMenu.Item.OVERLAY ->
				{
					prefs.streamOverlay = !prefs.streamOverlay
					rows.say(StreamMenu.Item.OVERLAY, StreamMenu.overlaySays(this, prefs.streamOverlay))
					binding.hud.numbers(if(prefs.streamOverlay) liveHistory else null)
				}
				StreamMenu.Item.TIMER ->
				{
					setSleep(StreamMenu.nextTimer(sleepMin))
					android.util.Log.i("PSRelay", "sleep timer: ${if(sleepMin == 0) "off" else "$sleepMin min"}")
					rows.say(StreamMenu.Item.TIMER, StreamMenu.timerSays(this, sleepMin, sleepLeftMin()))
					watchSleep()
				}
				StreamMenu.Item.END -> { dialog.dismiss(); askEnd(false) }
			}
		}
	}

	/** "End the stream?", Keep playing first and picked; the sleep timer asks the same way, with its seconds. */
	private fun askEnd(sleep: Boolean)
	{
		if(streamMenu?.isShowing == true || dialog != null)
			return
		val rows = StreamMenu.endRows(this)
		val minutes = ((android.os.SystemClock.elapsedRealtime() - playStart) / 60_000L).toInt()
		val secondsLeft = { ((sleepAt - android.os.SystemClock.elapsedRealtime() + 999L) / 1000L).toInt() }
		val header = StreamMenuStats.title(this, getString(if(sleep) R.string.psrelay_sleep_title else R.string.psrelay_end_title),
			if(sleep) getString(R.string.psrelay_sleep_sub, secondsLeft()) else if(minutes > 0 && played) getString(R.string.psrelay_end_so_far, minutes) else null)
		val by = if(sleep) "user: sleep timer's question" else "user: stream menu End stream"
		val asking = menuPanel(header, rows, 0.44) { dialog, position ->
			when(rows.rows[position].id)
			{
				StreamMenu.End.KEEP -> { if(sleep) setSleep(0); dialog.dismiss() }
				StreamMenu.End.END -> { dialog.dismiss(); endBy = by; finish() }
				StreamMenu.End.REST -> { dialog.dismiss(); endBy = "$by, End and rest"; endAndRest() }
			}
		}
		if(!sleep)
			return
		val count = object: Runnable {
			override fun run()
			{
				val left = secondsLeft()
				if(left <= 0)
				{
					android.util.Log.i("PSRelay", "sleep timer: nobody answered, ending the stream")
					endBy = "app: sleep timer"
					asking.dismiss()
					finish()
					return
				}
				header.findViewById<android.widget.TextView>(R.id.sub).text = getString(R.string.psrelay_sleep_sub, left)
				uiVisibilityHandler.postDelayed(this, 1000L)
			}
		}
		uiVisibilityHandler.postDelayed(count, 1000L)
		// Only an answer turns the timer off, Keep playing or Back. A reconnect closes the question too, and it asks again after.
		asking.setOnCancelListener { setSleep(0) }
		asking.setOnDismissListener {
			uiVisibilityHandler.removeCallbacks(count)
			if(streamMenu === asking) streamMenu = null
		}
	}

	private var resting = false

	/** The PS5 closes the stream itself when it goes to rest; if it doesn't, this screen closes a moment later. */
	private fun endAndRest()
	{
		if(resting) return
		resting = true
		android.util.Log.i("PSRelay", "End and rest: asking the PS5 to go into rest mode: ${viewModel.session.rest()}")
		uiVisibilityHandler.postDelayed({ if(!isFinishing) finish() }, REST_WAIT_MS)
	}

	override fun onGenericMotionEvent(event: MotionEvent): Boolean
	{
		// v2.19: a click from a pointer-like device the stream didn't
		// capture, logged once per device and button like the keys above.
		if(event.actionMasked == MotionEvent.ACTION_BUTTON_PRESS && keyLog.first(event.deviceId, -1, event.actionButton))
			android.util.Log.i("PSRelay", "button: pointer click (button %d) from \"%s\" source=0x%x -> nothing".format(
				event.actionButton, event.device?.name ?: "unknown", event.source))
		return viewModel.input.onGenericMotionEvent(event) || super.onGenericMotionEvent(event)
	}
}

enum class TransformMode
{
	FIT,
	STRETCH,
	ZOOM;

	companion object
	{
		fun fromButton(displayModeButtonId: Int)
			= when (displayModeButtonId)
			{
				R.id.display_mode_stretch_button -> STRETCH
				R.id.display_mode_zoom_button -> ZOOM
				else -> FIT
			}
	}
}

class TextureViewTransform(private val videoProfile: ConnectVideoProfile, private val textureView: TextureView)
{
	private val contentWidth : Float get() = videoProfile.width.toFloat()
	private val contentHeight : Float get() = videoProfile.height.toFloat()
	val viewWidth : Float get() = textureView.width.toFloat()
	val viewHeight : Float get() = textureView.height.toFloat()
	private val contentAspect : Float get() =  contentHeight / contentWidth

	fun resolutionFor(mode: TransformMode): Resolution
		= when(mode)
		{
			TransformMode.STRETCH -> strechedResolution
			TransformMode.ZOOM -> zoomedResolution
			TransformMode.FIT -> normalResolution
		}

	private val strechedResolution get() = Resolution(viewWidth, viewHeight)

	private val zoomedResolution get() =
		if(viewHeight > viewWidth * contentAspect)
		{
			val zoomFactor = viewHeight / contentHeight
			Resolution(contentWidth * zoomFactor, viewHeight)
		}
		else
		{
			val zoomFactor = viewWidth / contentWidth
			Resolution(viewWidth, contentHeight * zoomFactor)
		}

	private val normalResolution get() =
		if(viewHeight > viewWidth * contentAspect)
			Resolution(viewWidth, viewWidth * contentAspect)
		else
			Resolution(viewHeight / contentAspect, viewHeight)
}


data class Resolution(val width: Float, val height: Float)
