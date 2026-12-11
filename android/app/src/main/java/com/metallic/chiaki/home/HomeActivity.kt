// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.graphics.Color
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
			KeyEvent.KEYCODE_BUTTON_L1 -> "l1"
			KeyEvent.KEYCODE_BUTTON_R1 -> "r1"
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
		val reason = if(r.resultCode == StreamActivity.RESULT_FAILED || again) d?.getStringExtra(StreamActivity.EXTRA_REASON) else null
		val end = PsrApi.StreamEnd(played, reason, d?.getDoubleExtra(StreamActivity.EXTRA_PLAYED_S, 0.0) ?: 0.0,
			d?.getLongExtra(StreamActivity.EXTRA_UNREPAIRED, 0L) ?: 0L, d?.getBooleanExtra(StreamActivity.EXTRA_DROP, false) ?: false, again,
			(d?.getLongExtra(StreamActivity.EXTRA_MEASURED_KBPS, 0L) ?: 0L) / 1000.0,
			d?.getBooleanExtra(StreamActivity.EXTRA_GRADUAL, true) ?: true,
			d?.getBooleanExtra(StreamActivity.EXTRA_REFRESH, false) ?: false)
		// v1.87: this stream's logs to the private logs repository, sent between streams.
		// The mark is taken before a reconnect can start the next stream.
		val logStart = com.metallic.chiaki.common.LogUpload.takeMark()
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

	private val psnLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
		val error = if(r.resultCode == RESULT_OK) null else r.data?.getStringExtra("error")
		worker.execute { api.psnSignInDone(error) }
	}

	@SuppressLint("SetJavaScriptEnabled")
	override fun onCreate(savedInstanceState: Bundle?)
	{
		super.onCreate(savedInstanceState)
		com.metallic.chiaki.common.CaBundle.install(this) // before anything uses PSN's HTTPS (v1.66)
		com.metallic.chiaki.common.LogUpload.start(this) // v1.87: sends stream logs left queued
		window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
		WindowCompat.setDecorFitsSystemWindows(window, false)
		WindowInsetsControllerCompat(window, window.decorView).let {
			it.hide(WindowInsetsCompat.Type.systemBars())
			it.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
		}
		api = PsrApi(this)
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
		}
		// Check for an update quietly a few seconds after start, as on Windows.
		main.postDelayed({ worker.execute { api.checkUpdate() } }, 4000)
	}

	override fun onDestroy()
	{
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

	fun startStream(info: ConnectInfo, picture: com.metallic.chiaki.stream.PictureSettings, refreshNotBefore: Long = 0L, launchGame: String? = null) = com.metallic.chiaki.common.LogUpload.markStream().let { streamLauncher.launch(Intent(this, StreamActivity::class.java)
		.putExtra(StreamActivity.EXTRA_CONNECT_INFO, info).putExtra(StreamActivity.EXTRA_FIT, picture.fit)
		.putExtra(StreamActivity.EXTRA_PICTURE, picture).putExtra(StreamActivity.EXTRA_REFRESH_NOT_BEFORE, refreshNotBefore)
		.putExtra(StreamActivity.EXTRA_LAUNCH_GAME, launchGame)) }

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
		val action = actionFor(event.keyCode) ?: return super.dispatchKeyEvent(event)
		if(event.action == KeyEvent.ACTION_DOWN && pageReady)
		{
			val direction = action in setOf("up", "down", "left", "right")
			if(event.repeatCount == 0 || direction)
				nav(action)
		}
		return true // the page moves focus itself, as on Windows
	}

	// Sticks and hats (many pads send the D-pad as a hat): one step, then repeats while held.
	private var held: String? = null
	private val repeat = object: Runnable {
		override fun run() { held?.let { nav(it); main.postDelayed(this, 110) } }
	}

	override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean
	{
		if(event.source and InputDevice.SOURCE_JOYSTICK != InputDevice.SOURCE_JOYSTICK || event.action != MotionEvent.ACTION_MOVE)
			return super.dispatchGenericMotionEvent(event)
		noteDevice(event.device)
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

	/** The connected controller, in the shape the Windows app reports it. */
	fun controllerInfo(): JSONObject
	{
		// The one last used first, then a PlayStation controller, then any other.
		val ids = InputDevice.getDeviceIds().toList().sortedBy { id ->
			val d = InputDevice.getDevice(id)
			when { id == lastPad -> 0; d?.vendorId == SONY -> 1; else -> 2 }
		}
		for(id in ids)
		{
			val d = InputDevice.getDevice(id) ?: continue
			if(d.isVirtual || d.sources and InputDevice.SOURCE_GAMEPAD != InputDevice.SOURCE_GAMEPAD)
				continue
			val o = JSONObject().put("connected", true).put("name", d.name).put("family", family(d.vendorId, d.productId, d.name)).put("wired", false)
			var pct: Any = JSONObject.NULL
			if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.S)
			{
				val c = d.batteryState.capacity
				if(d.batteryState.isPresent && !c.isNaN())
					pct = Math.round(c * 100)
			}
			return o.put("pct", pct)
		}
		return JSONObject().put("connected", false).put("pct", JSONObject.NULL).put("wired", false).put("name", "").put("family", "ps5")
	}

	private fun controllerChanged() = emit(controllerInfo().put("type", "controller"))
	override fun onInputDeviceAdded(deviceId: Int) = controllerChanged()
	override fun onInputDeviceRemoved(deviceId: Int) = controllerChanged()
	override fun onInputDeviceChanged(deviceId: Int) = controllerChanged()
}
