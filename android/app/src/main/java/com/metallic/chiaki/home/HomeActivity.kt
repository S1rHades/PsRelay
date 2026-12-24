// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.hardware.BatteryState
import android.hardware.input.InputManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import com.metallic.chiaki.lib.ConnectInfo
import com.metallic.chiaki.psn.PsnSignInActivity
import com.metallic.chiaki.session.ButtonMap
import com.metallic.chiaki.stream.StreamActivity
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors

/**
 * PSRelay v1.65: the home screen, the very same page as the Windows app
 * (psrelay/ui/web, copied into the APK's assets by scripts/build_android.sh),
 * in a full-screen WebView. The page calls PsrApi through window.PSRelayNative
 * (bridge.js); the controller drives it with the same nav actions the Windows
 * app sends (psrelay/input/gamepad.py).
 */
class HomeActivity: AppCompatActivity(), InputManager.InputDeviceListener
{
	companion object
	{
		private const val TAG = "PSRelay"
		const val PAGE = "file:///android_asset/web/index.html"
		private const val SONY = 0x054C
		private val PS4_PRODUCTS = setOf(0x05C4, 0x09CC, 0x0BA0)

		/** Key → the page's nav action (nav.js), as the Windows app maps the controller. */
		fun actionFor(keyCode: Int): String? = when(keyCode)
		{
			KeyEvent.KEYCODE_DPAD_UP -> "up"
			KeyEvent.KEYCODE_DPAD_DOWN -> "down"
			KeyEvent.KEYCODE_DPAD_LEFT -> "left"
			KeyEvent.KEYCODE_DPAD_RIGHT -> "right"
			KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_NUMPAD_ENTER -> "cross"
			KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BACK, KeyEvent.KEYCODE_ESCAPE -> "circle"
			KeyEvent.KEYCODE_BUTTON_Y -> "triangle"
			KeyEvent.KEYCODE_BUTTON_X -> "square"
			KeyEvent.KEYCODE_BUTTON_START, KeyEvent.KEYCODE_MENU -> "options"
			// The TV remote's own keys do L1 and R1 (v2.40).
			KeyEvent.KEYCODE_BUTTON_L1, KeyEvent.KEYCODE_MEDIA_REWIND, KeyEvent.KEYCODE_CHANNEL_DOWN -> "l1"
			KeyEvent.KEYCODE_BUTTON_R1, KeyEvent.KEYCODE_MEDIA_FAST_FORWARD, KeyEvent.KEYCODE_CHANNEL_UP -> "r1"
			KeyEvent.KEYCODE_BUTTON_L2 -> "l2"
			KeyEvent.KEYCODE_BUTTON_R2 -> "r2"
			else -> null
		}

		fun family(vendor: Int, product: Int, name: String): String = when
		{
			vendor == SONY && product in PS4_PRODUCTS -> "ps4"
			vendor == SONY -> "ps5"
			vendor == 0x045E -> "xbox"
			vendor == 0x057E -> "switch"
			name.contains("DualSense", true) -> "ps5"
			name.contains("Wireless Controller", true) -> "ps4"
			name.contains("Xbox", true) || vendor == 0x0955 -> "xbox" // NVIDIA's Shield controller: A/B/X/Y like Xbox
			else -> "generic"
		}
	}

	private lateinit var webView: WebView
	lateinit var api: PsrApi
		private set
	private val worker = Executors.newCachedThreadPool()
	private val main = Handler(Looper.getMainLooper())
	private var pageReady = false

	private val streamLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
		val d = r.data
		val played = d?.getBooleanExtra(StreamActivity.EXTRA_PLAYED, false) ?: false
		val again = r.resultCode == StreamActivity.RESULT_RECONNECT
		holdScreenMode(if(again || r.resultCode == StreamActivity.RESULT_FAILED) StreamActivity.screenModeId else 0)
		val reason = if(r.resultCode == StreamActivity.RESULT_FAILED || again) d?.getStringExtra(StreamActivity.EXTRA_REASON) else null
		val end = PsrApi.StreamEnd(played, reason, d?.getDoubleExtra(StreamActivity.EXTRA_PLAYED_S, 0.0) ?: 0.0,
			d?.getLongExtra(StreamActivity.EXTRA_UNREPAIRED, 0L) ?: 0L, d?.getBooleanExtra(StreamActivity.EXTRA_DROP, false) ?: false, again,
			(d?.getLongExtra(StreamActivity.EXTRA_MEASURED_KBPS, 0L) ?: 0L) / 1000.0,
			d?.getBooleanExtra(StreamActivity.EXTRA_GRADUAL, true) ?: true,
			d?.getBooleanExtra(StreamActivity.EXTRA_REFRESH, false) ?: false)
		// v1.87: this stream's logs to the private logs repository, sent between streams.
		// The mark is taken before a reconnect can start the next stream.
		val logStart = com.metallic.chiaki.common.LogUpload.takeMark(this)
		val logEnd = System.currentTimeMillis()
		worker.execute { api.streamEnded(end) }
		if(api.logsConsent)
		{
			// v1.93: who ended it and the stream settings, not only the result code.
			val by = d?.getStringExtra(StreamActivity.EXTRA_BY).orEmpty()
			val summary = org.json.JSONObject().put("result", r.resultCode).put("ended_by", by.ifEmpty { org.json.JSONObject.NULL })
				.put("connect_s", d?.getDoubleExtra(StreamActivity.EXTRA_CONNECT_S, -1.0)?.takeIf { it >= 0 } ?: org.json.JSONObject.NULL)
				.put("end", end.toString()).put("settings", api.studySettings).toString(1)
			worker.execute { com.metallic.chiaki.common.LogUpload.queueStream(this, logStart, logEnd, summary, com.metallic.chiaki.common.LogManager(this), api.consoleNames) }
		}
	}

	/** v2.32: between two tries of one stream the TV keeps the stream's refresh rate:
	 *  going back to its own and changing again would blank it twice. 0 lets go. */
	fun holdScreenMode(id: Int) = runOnUiThread {
		if(window.attributes.preferredDisplayModeId != id)
			window.attributes = window.attributes.also { it.preferredDisplayModeId = id }
	}

	private val psnLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
		val error = if(r.resultCode == RESULT_OK) null else r.data?.getStringExtra("error")
		worker.execute { api.psnSignInDone(error) }
	}

	@SuppressLint("SetJavaScriptEnabled")
	override fun onCreate(savedInstanceState: Bundle?)
	{
		super.onCreate(savedInstanceState)
		// v2.40: a PS5's card on the TV's home screen. While a stream runs it just goes back to it.
		if(savedInstanceState == null && com.metallic.chiaki.common.LogUpload.streams == 0)
			HomeCards.want(intent)
		// v2.28: the TV's launcher and the installer's Open start PSRelay with
		// different intents, and Android then puts a second home screen on top of
		// the running stream. Step aside: what was open is right underneath.
		if(!isTaskRoot && (intent.action == Intent.ACTION_MAIN || intent.action == HomeCards.ACTION_CONNECT))
		{
			Log.i(TAG, "PSRelay is already open: going back to it")
			finish()
			return
		}
		com.metallic.chiaki.common.CaBundle.install(this) // before anything uses PSN's HTTPS (v1.66)
		com.metallic.chiaki.common.LogUpload.start(this) // v1.87: sends stream logs left queued
		window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
		WindowCompat.setDecorFitsSystemWindows(window, false)
		WindowInsetsControllerCompat(window, window.decorView).let {
			it.hide(WindowInsetsCompat.Type.systemBars())
			it.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
		}
		api = PsrApi(this)
		// v2.33: PSRelay died during its last stream: that stream's logs, which
		// nothing had queued, with how it died. Only with log sharing on.
		com.metallic.chiaki.common.LogUpload.takeDied(this)?.let { (start, how) ->
			Log.w(TAG, "PSRelay died during its last stream: $how")
			val now = System.currentTimeMillis()
			val summary = org.json.JSONObject().put("ended_by", "died: $how").put("settings", api.studySettings).toString(1)
			if(api.logsConsent) worker.execute { com.metallic.chiaki.common.LogUpload.queueStream(this, start, now, summary, com.metallic.chiaki.common.LogManager(this), api.consoleNames, died = true) }
		}
		webView = WebView(this)
		webView.setBackgroundColor(Color.parseColor("#05070d"))
		webView.settings.javaScriptEnabled = true
		webView.settings.domStorageEnabled = true
		webView.settings.mediaPlaybackRequiresUserGesture = false
		webView.settings.useWideViewPort = true
		webView.settings.loadWithOverviewMode = true
		webView.settings.setSupportZoom(false)
		webView.settings.textZoom = 100
		webView.isFocusable = true
		webView.webChromeClient = object: WebChromeClient() {
			override fun onConsoleMessage(m: android.webkit.ConsoleMessage): Boolean
			{
				Log.i(TAG, "page: ${m.message()} (${m.sourceId().substringAfterLast('/')}:${m.lineNumber()})")
				return true
			}
		}
		webView.webViewClient = object: WebViewClient() {
			// Only PSRelay's own page loads here; anything else is refused.
			override fun shouldOverrideUrlLoading(view: WebView, request: android.webkit.WebResourceRequest) =
				!request.url.toString().startsWith("file:///android_asset/web/")
			override fun onPageFinished(view: WebView, url: String)
			{
				pageReady = true
				Log.i(TAG, "PSRelay home screen loaded")
			}
		}
		webView.addJavascriptInterface(Native(), "PSRelayNative")
		setContentView(webView)
		webView.requestFocus()
		webView.loadUrl(PAGE)
		(getSystemService(Context.INPUT_SERVICE) as InputManager).registerInputDeviceListener(this, main)
		// Load PSRelay's libchiaki now: a broken library shows at once, not at the first connect.
		worker.execute {
			Log.i(TAG, "libchiaki ready: ${com.metallic.chiaki.lib.ErrorCode(0)}")
			// The HTTPS PSN connections use, through libcurl (CI's start-up test checks this line).
			Log.i(TAG, "PSRelay TLS check: ${com.metallic.chiaki.lib.psrelayTlsCheck()}")
			// The game list of v2.3 to v2.33 (names, trophies, cover art) is gone: so is what it saved.
			java.io.File(filesDir, "library").deleteRecursively()
		}
		// Check for an update quietly a few seconds after start, as on Windows.
		main.postDelayed({ worker.execute { api.checkUpdate() } }, 4000)
		worker.execute { api.homeCards() }
	}

	override fun onResume()
	{
		super.onResume()
		if(pageReady)
			emit(JSONObject().put("type", "wanted_ps5")) // the page asks for it itself when it starts
	}

	override fun onDestroy()
	{
		if(!::webView.isInitialized)
		{
			super.onDestroy() // stepped aside in onCreate
			return
		}
		(getSystemService(Context.INPUT_SERVICE) as InputManager).unregisterInputDeviceListener(this)
		main.removeCallbacksAndMessages(null)
		worker.shutdown()
		webView.destroy()
		super.onDestroy()
	}

	/** window.PSRelayNative: one call from bridge.js, answered through __psrReply. */
	inner class Native
	{
		@JavascriptInterface
		fun call(name: String, args: String, id: Int)
		{
			worker.execute {
				val reply = try { JSONObject().put("value", api.call(name, JSONArray(args)) ?: JSONObject.NULL).also {
					if(name == "get_state") Log.i(TAG, "PSRelay home: get_state answered") // CI's start-up test looks for this
				} }
				catch(e: Exception) { Log.e(TAG, "api.$name failed", e); JSONObject().put("error_js", e.message ?: e.toString()) }
				val js = "window.__psrReply && __psrReply($id, ${JSONObject.quote(reply.toString())})"
				runOnUiThread { if(!isDestroyed) webView.evaluateJavascript(js, null) }
			}
		}
	}

	/** An event for the page, as the Windows app pushes them (PSR.onEvent). */
	fun emit(event: JSONObject)
	{
		val js = "window.PSR && PSR.onEvent($event)"
		runOnUiThread { if(!isDestroyed) webView.evaluateJavascript(js, null) }
	}

	fun openPsnSignIn() = psnLauncher.launch(Intent(this, PsnSignInActivity::class.java))

	fun startStream(info: ConnectInfo, picture: com.metallic.chiaki.stream.PictureSettings, refreshNotBefore: Long = 0L) = com.metallic.chiaki.common.LogUpload.markStream(this).let { streamLauncher.launch(Intent(this, StreamActivity::class.java)
		.putExtra(StreamActivity.EXTRA_CONNECT_INFO, info).putExtra(StreamActivity.EXTRA_FIT, picture.fit)
		.putExtra(StreamActivity.EXTRA_PICTURE, picture).putExtra(StreamActivity.EXTRA_REFRESH_NOT_BEFORE, refreshNotBefore)) }

	// ---- the controller ----------------------------------------------------
	private fun nav(action: String) = emit(JSONObject().put("type", "nav").put("action", action))

	private var lastPad = -1

	/** The controller in your hand decides the prompts, not the first one Android lists. */
	private fun noteDevice(device: InputDevice?)
	{
		if(device == null || device.id == lastPad || device.sources and InputDevice.SOURCE_GAMEPAD != InputDevice.SOURCE_GAMEPAD)
			return
		lastPad = device.id
		controllerChanged()
	}

	override fun dispatchKeyEvent(event: KeyEvent): Boolean
	{
		noteDevice(event.device)
		if(watchKey(event) || captureKey(event))
			return true
		if(remoteOk(event))
			return true
		val action = actionFor(event.keyCode) ?: return super.dispatchKeyEvent(event)
		if(event.action == KeyEvent.ACTION_DOWN && pageReady)
		{
			val direction = action in setOf("up", "down", "left", "right")
			if(event.repeatCount == 0 || direction)
				nav(action)
		}
		return true // the page moves focus itself, as on Windows
	}

	private var okHeld = false

	/** v2.40: a TV remote has no Square. Holding its OK does Square's job (the item's own menu), so a short OK acts when it's let go. */
	private fun remoteOk(event: KeyEvent): Boolean
	{
		if(event.keyCode != KeyEvent.KEYCODE_DPAD_CENTER || fromPad(event.source) || !pageReady)
			return false
		if(event.action == KeyEvent.ACTION_DOWN)
		{
			if(event.repeatCount == 0) okHeld = false
			else if(!okHeld && event.eventTime - event.downTime >= 500L) { okHeld = true; nav("square") }
		}
		else if(event.action == KeyEvent.ACTION_UP && !okHeld && !event.isCanceled)
			nav("cross")
		return true
	}

	// Sticks and hats (many pads send the D-pad as a hat): one step, then repeats while held.
	private var held: String? = null
	private val repeat = object: Runnable {
		override fun run() { if(!capturing) held?.let { nav(it); main.postDelayed(this, 110) } }
	}

	override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean
	{
		if(event.source and InputDevice.SOURCE_JOYSTICK != InputDevice.SOURCE_JOYSTICK || event.action != MotionEvent.ACTION_MOVE)
			return super.dispatchGenericMotionEvent(event)
		noteDevice(event.device)
		if(watchMotion(event) || captureMotion(event))
			return true
		val x = event.getAxisValue(MotionEvent.AXIS_HAT_X).let { if(it != 0f) it else event.getAxisValue(MotionEvent.AXIS_X) }
		val y = event.getAxisValue(MotionEvent.AXIS_HAT_Y).let { if(it != 0f) it else event.getAxisValue(MotionEvent.AXIS_Y) }
		val dir = when
		{
			y < -0.6f -> "up"
			y > 0.6f -> "down"
			x < -0.6f -> "left"
			x > 0.6f -> "right"
			else -> null
		}
		if(dir != held)
		{
			main.removeCallbacks(repeat)
			held = dir
			if(dir != null && pageReady)
			{
				nav(dir)
				main.postDelayed(repeat, 420)
			}
		}
		return true
	}

	/** The controller in use: the one last used, then a PlayStation controller, then any other. */
	private fun currentPad(): InputDevice? = InputDevice.getDeviceIds().toList().sortedBy { id ->
		val d = InputDevice.getDevice(id)
		when { id == lastPad -> 0; d?.vendorId == SONY -> 1; else -> 2 }
	}.mapNotNull { InputDevice.getDevice(it) }.firstOrNull { d ->
		!d.isVirtual && d.sources and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD
	}

	/** The connected controller, in the shape the Windows app reports it. */
	fun controllerInfo(): JSONObject
	{
		currentPad()?.let { d ->
			val o = JSONObject().put("connected", true).put("name", d.name).put("family", family(d.vendorId, d.productId, d.name))
			var pct: Any = JSONObject.NULL
			if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.S)
			{
				val c = d.batteryState.capacity
				// Running on its battery means Bluetooth: Android has no call that names the connection.
				if(d.batteryState.isPresent && d.batteryState.status == BatteryState.STATUS_DISCHARGING && !c.isNaN())
					pct = Math.round(c * 100)
			}
			return o.put("pct", pct)
		}
		return JSONObject().put("connected", false).put("pct", JSONObject.NULL).put("name", "").put("family", "ps5")
	}

	/** Every connected controller, for the list in Settings (v2.40). */
	fun controllers(): JSONArray = JSONArray(InputDevice.getDeviceIds().toList().mapNotNull { InputDevice.getDevice(it) }
		.filter { !it.isVirtual && it.sources and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD }.map { d ->
			val bat = if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) d.batteryState else null
			val onBattery = bat != null && bat.isPresent && bat.status == BatteryState.STATUS_DISCHARGING && !bat.capacity.isNaN()
			JSONObject().put("name", d.name).put("family", family(d.vendorId, d.productId, d.name)).put("used", d.id == (currentPad()?.id ?: -1))
				.put("bluetooth", if(onBattery) true else JSONObject.NULL).put("pct", if(onBattery) Math.round(bat!!.capacity * 100) else JSONObject.NULL)
		})

	// ---- controller test (v2.40): the page gets what is held, not menu presses. Only on home, never in a stream.
	@Volatile private var watching = false
	private val heldKeys = linkedSetOf<String>()
	private var axes = FloatArray(6) // left x y, right x y, triggers
	private var padSent = ""

	fun watchController(on: Boolean): Boolean
	{
		main.post { stopRepeat(); heldKeys.clear(); axes = FloatArray(6); padSent = ""; watching = on; if(on) main.post(padTick) }
		return true
	}

	// 30 times a second at most, and only when something moved (at rest too, once a second, so the page can tell).
	private val padTick = object: Runnable {
		private var idle = 0
		override fun run()
		{
			if(!watching) return
			val p = axes.map { Math.round(it * 100) }
			val on = heldKeys + listOfNotNull("l2".takeIf { p[4] > 5 }, "r2".takeIf { p[5] > 5 })
			val state = JSONObject().put("on", JSONArray(on.toList())).put("l", JSONArray(p.subList(0, 2))).put("r", JSONArray(p.subList(2, 4))).put("t", JSONArray(p.subList(4, 6)))
			if(state.toString() != padSent || ++idle >= 30)
			{
				idle = 0
				padSent = state.toString()
				emit(JSONObject().put("type", "pad").put("state", state))
			}
			main.postDelayed(this, 33)
		}
	}

	private fun watchKey(event: KeyEvent): Boolean
	{
		if(!watching || !fromPad(event.source)) return false
		ButtonMap.physicalFor(event.keyCode, prefs.swapCrossMoon)?.let { if(event.action == KeyEvent.ACTION_DOWN) heldKeys.add(it) else heldKeys.remove(it) }
		return true
	}

	private fun watchMotion(event: MotionEvent): Boolean
	{
		if(!watching) return false
		fun ax(a: Int) = event.getAxisValue(a)
		axes = floatArrayOf(ax(MotionEvent.AXIS_X), ax(MotionEvent.AXIS_Y), ax(MotionEvent.AXIS_Z), ax(MotionEvent.AXIS_RZ),
			maxOf(ax(MotionEvent.AXIS_LTRIGGER), ax(MotionEvent.AXIS_BRAKE)), maxOf(ax(MotionEvent.AXIS_RTRIGGER), ax(MotionEvent.AXIS_GAS)))
		val hx = ax(MotionEvent.AXIS_HAT_X); val hy = ax(MotionEvent.AXIS_HAT_Y)
		for((k, held) in listOf("left" to (hx < -0.5f), "right" to (hx > 0.5f), "up" to (hy < -0.5f), "down" to (hy > 0.5f)))
			if(held) heldKeys.add(k) else heldKeys.remove(k)
		return true
	}

	private fun controllerChanged() = emit(controllerInfo().put("type", "controller"))

	// ---- button mapping (v2.24), the Windows page's calls ------------------
	// Listening only happens here on the home screen, never in a stream.
	private val prefs by lazy { com.metallic.chiaki.common.Preferences(this) }
	@Volatile private var capturing = false
	private var swallowUntil = 0L // the found button's release (and bounce) mustn't move the page

	private fun fromPad(source: Int) = source and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD

	/** A controller key while listening is the button found; a remote still moves the page. */
	private fun captureKey(event: KeyEvent): Boolean
	{
		if(!fromPad(event.source))
			return false
		if(capturing && event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0)
		{
			found(ButtonMap.physicalFor(event.keyCode, prefs.swapCrossMoon))
			return true
		}
		return capturing || android.os.SystemClock.uptimeMillis() < swallowUntil
	}

	/** The D-pad as a hat and triggers as axes count too; the sticks don't. */
	private fun captureMotion(event: MotionEvent): Boolean
	{
		if(!capturing)
			return android.os.SystemClock.uptimeMillis() < swallowUntil
		stopRepeat()
		val hx = event.getAxisValue(MotionEvent.AXIS_HAT_X)
		val hy = event.getAxisValue(MotionEvent.AXIS_HAT_Y)
		val k = when
		{
			hy < -0.5f -> "up"
			hy > 0.5f -> "down"
			hx < -0.5f -> "left"
			hx > 0.5f -> "right"
			event.getAxisValue(MotionEvent.AXIS_LTRIGGER) > 0.5f || event.getAxisValue(MotionEvent.AXIS_BRAKE) > 0.5f -> "l2"
			event.getAxisValue(MotionEvent.AXIS_RTRIGGER) > 0.5f || event.getAxisValue(MotionEvent.AXIS_GAS) > 0.5f -> "r2"
			else -> null
		}
		if(k != null)
			found(k)
		return true
	}

	private fun found(k: String?)
	{
		capturing = false
		swallowUntil = android.os.SystemClock.uptimeMillis() + 350
		val reason = when { k == null -> "unknown"; k in ButtonMap.TV_KEEPS -> "ps"; else -> null }
		emit(JSONObject().put("type", "remap_found").put("button", if(reason == null) k else JSONObject.NULL).put("reason", reason ?: JSONObject.NULL))
	}

	private fun padKey(d: InputDevice) = ButtonMap.deviceKey(d.vendorId, d.productId)

	/** One row per button, as Windows: what it sends now. PS and the touchpad are the TV's. */
	fun mappingInfo(): JSONObject
	{
		val d = currentPad() ?: return JSONObject().put("connected", false)
		val map = prefs.buttonMap(padKey(d))
		val rows = JSONArray()
		for(k in ButtonMap.KEYS)
		{
			val r = JSONObject().put("key", k).put("label", ButtonMap.LABEL[k])
			if(k in ButtonMap.TV_KEEPS)
				r.put("locked", if(k == "ps") "Kept by the TV" else "Not a button on TV")
			else
			{
				val v = ButtonMap.sends(map, k)
				r.put("sends", v).put("sends_label", ButtonMap.LABEL[v]).put("custom", v != k)
			}
			rows.put(r)
		}
		return JSONObject().put("connected", true).put("name", d.name).put("vidpid", padKey(d))
			.put("family", family(d.vendorId, d.productId, d.name)).put("customised", map.isNotEmpty())
			.put("rows", rows).put("targets", JSONArray(ButtonMap.KEYS))
	}

	fun findButton(): JSONObject
	{
		if(currentPad() == null)
			return JSONObject().put("ok", false).put("error", "Connect a controller first.")
		capturing = true
		main.post { stopRepeat() } // a stick held while Square was pressed mustn't keep moving the page
		return JSONObject().put("ok", true)
	}

	fun cancelCapture() { capturing = false }

	private fun stopRepeat() { main.removeCallbacks(repeat); held = null }

	fun assignButton(button: String, job: String): JSONObject
	{
		val d = currentPad() ?: return JSONObject().put("ok", false).put("error", "Connect a controller first.")
		if(button !in ButtonMap.KEYS || button in ButtonMap.TV_KEEPS || job !in ButtonMap.KEYS)
			return JSONObject().put("ok", false).put("error", "That button can't be changed.")
		prefs.setButtonMap(padKey(d), ButtonMap.assign(prefs.buttonMap(padKey(d)), button, job))
		Log.i(TAG, "ui: button mapping ${padKey(d)}: $button sends $job")
		return JSONObject().put("ok", true).put("info", mappingInfo())
	}

	fun resetMapping(): JSONObject
	{
		val d = currentPad() ?: return JSONObject().put("ok", false).put("error", "Connect a controller first.")
		prefs.setButtonMap(padKey(d), emptyMap())
		Log.i(TAG, "ui: button mapping ${padKey(d)}: restored the default layout")
		return JSONObject().put("ok", true).put("info", mappingInfo())
	}
	override fun onInputDeviceAdded(deviceId: Int) = controllerChanged()
	override fun onInputDeviceRemoved(deviceId: Int) = controllerChanged()
	override fun onInputDeviceChanged(deviceId: Int) = controllerChanged()
}
