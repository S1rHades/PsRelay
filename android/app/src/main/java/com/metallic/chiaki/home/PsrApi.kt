// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

package com.metallic.chiaki.home

import android.content.Context
import android.util.Log
import com.metallic.chiaki.BuildConfig
import com.metallic.chiaki.common.MacAddress
import com.metallic.chiaki.common.RegisteredHost
import com.metallic.chiaki.common.getDatabase
import com.metallic.chiaki.discovery.DiscoveryManager
import com.metallic.chiaki.lib.*
import com.metallic.chiaki.psn.PsnAuth
import com.metallic.chiaki.psn.PsnStore
import com.metallic.chiaki.update.UpdateCheck
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.InetSocketAddress
import java.nio.charset.StandardCharsets
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit

/**
 * PSRelay v1.65: the Windows app's API (psrelay/ui/app.py, class Api) for
 * the same home screen (psrelay/ui/web), on Android TV. Each method takes the
 * same arguments and returns the same shapes, so the page works unchanged.
 * Calls run on a worker thread (HomeActivity); events go to PSR.onEvent.
 */
class PsrApi(private val home: HomeActivity)
{
	/** How a stream screen ended (StreamActivity's result). */
	data class StreamEnd(val played: Boolean, val reason: String?, val playedS: Double = 0.0, val unrepaired: Long = 0,
		val drop: Boolean = false, val reconnect: Boolean = false, val measuredMbps: Double = 0.0,
		val gradual: Boolean = true, val refresh: Boolean = false)

	companion object
	{
		private const val TAG = "PSRelay"
		// v1.93: page calls that are user actions -> which arguments may be logged (by position)
		private val UI_ACTIONS = mapOf(
			"connect" to listOf(0), "disconnect" to listOf(0), "reconnect" to listOf(0), "retry_now" to listOf(),
			"set_console_route" to listOf(0, 1), "remove_console" to listOf(0), "add_console" to listOf(), "add_psn_console" to listOf(),
			"pair_console" to listOf(), "discover" to listOf(), "set_lan_search" to listOf(0), "set_logs_consent" to listOf(0),
			"save_settings" to listOf(), "apply_settings" to listOf(), "restore_defaults" to listOf(), "check_update" to listOf(),
			"install_update" to listOf(), "psn_sign_in" to listOf(), "psn_phone_start" to listOf(), "psn_sign_out" to listOf(),
			"quit" to listOf(), "games_refresh" to listOf(), "game_pin" to listOf(), "game_hide" to listOf(), "games_unhide" to listOf())
		// Settings whose values never go in the log (names).
		private val PRIVATE_KEYS = setOf("mic_device")
		val STEPS = listOf("Starting the streaming engine", "Loading your settings", "Checking your network", "Waking your PS5", "Connecting to console", "Streaming")
		val AWAY_STEPS = listOf("Starting the streaming engine", "Loading your settings", "Checking your network", "Signing in to PSN", "Connecting through PSN", "Streaming")
		const val SESSION_KEY_SIZE = 0x10 // CHIAKI_SESSION_AUTH_SIZE and the morning key
		private val ROUTES = setOf("auto", "home", "psn")
		private const val PSN_SETTLE_MS = 4000L // let the PS5 close the old PSN session first (as on Windows)
		private const val CONNECT_RETRIES = 3 // failed reconnect attempts in a row after a drop, at least (as on Windows)
		// v1.76, as on Windows (core/watchdog.py): through PSN 10 then 20 s after
		// each failed attempt, and at least 5 of them before giving up.
		private const val PSN_CONNECT_RETRY_MS = 10000L
		private const val PSN_CONNECT_RETRY_MAX_MS = 20000L
		private const val PSN_CONNECT_ATTEMPTS = 5


		/** Saved settings over the defaults, section by section (as AppConfig.load does). */
		fun merge(defaults: JSONObject, saved: JSONObject?): JSONObject
		{
			val out = JSONObject(defaults.toString())
			if(saved == null)
				return out
			for(k in saved.keys())
			{
				val d = out.opt(k)
				val v = saved.opt(k)
				if(d is JSONObject && v is JSONObject)
					for(kk in v.keys()) d.put(kk, v.opt(kk))
				else
					out.put(k, v)
			}
			// What this TV app can ask the PS5 for (Android's decoder path: up to 1080p).
			val st = out.getJSONObject("stream")
			// v1.84, as on Windows (config.py, version 5): the old default of
			// 30 Mbps becomes 40, and learned auto rates start over (v1.69-v1.83
			// stepped them down for the line's own loss: 20 while another app ran 40).
			val version = saved.optInt("config_version", 1)
			if(version < 5)
			{
				if(st.optInt("bitrate_mbps", 40) == 30)
					st.put("bitrate_mbps", 40)
				if(st.optString("fit") == "stretch")
					st.put("fit", "fit")
				val consoles = out.optJSONArray("consoles")
				if(consoles != null)
					for(i in 0 until consoles.length())
						consoles.optJSONObject(i)?.apply { put("auto_home_mbps", 0); put("auto_away_mbps", 0) }
				out.put("config_version", defaults.optInt("config_version", 5))
			}
			if(st.optInt("resolution", 1080) > 1080)
				st.put("resolution", 1080)
			if(st.optString("upscale_to") == "2160")
				st.put("upscale_to", "1440") // v1.91: 4K upscaling removed, a saved 4K is 2K
			return out
		}

		/** psrelay/core/validation.py parse_host, for what a TV remote can type. */
		fun parseHost(raw: String?): Pair<String?, String?>
		{
			var text = (raw ?: "").trim().replace(Regex("^[a-zA-Z]+://"), "").substringBefore('/')
			if(text.count { it == ':' } == 1)
				text = text.substringBefore(':')
			text = text.trim('[', ']', ' ')
			if(text.isEmpty())
				return null to "Enter your console's IP address."
			if(Regex("[0-9.]+").matches(text))
			{
				val parts = text.split(".")
				if(parts.size != 4 || parts.any { it.isEmpty() })
					return null to "An IP address has four numbers, like 192.168.1.20."
				val nums = parts.map { it.toIntOrNull() ?: return null to "That IP address has a typo in it." }
				if(nums.any { it > 255 })
					return null to "Each part of an IP address must be 0 to 255."
				if(nums.all { it == 0 } || nums[0] in 224..239)
					return null to "That address can't belong to a console."
				return nums.joinToString(".") to null
			}
			val label = Regex("^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$")
			val labels = text.trimEnd('.').split(".")
			if(labels.all { label.matches(it) })
				return text.trimEnd('.').lowercase() to null
			return null to "That doesn't look like an IP address or hostname."
		}

		fun parsePin(raw: String?): Pair<String?, String?>
		{
			val digits = (raw ?: "").filter { it.isDigit() }.map { Character.getNumericValue(it) }.joinToString("")
			if(digits.isEmpty())
				return null to "Enter the 8-digit PIN shown on your PS5."
			if(digits.length != 8)
				return null to "The PIN has 8 digits; you entered ${digits.length}."
			return digits to null
		}

		fun videoProfile(stream: JSONObject): ConnectVideoProfile
		{
			val res = if(stream.optInt("resolution", 1080) <= 720) VideoResolutionPreset.RES_720P else VideoResolutionPreset.RES_1080P
			val fps = if(stream.optInt("fps", 60) == 30) VideoFPSPreset.FPS_30 else VideoFPSPreset.FPS_60
			val codec = when(stream.optString("codec")) { "h264" -> Codec.CODEC_H264; "h265_hdr" -> Codec.CODEC_H265_HDR; else -> Codec.CODEC_H265 }
			return ConnectVideoProfile.preset(res, fps, codec).copy(bitrate = stream.optInt("bitrate_mbps", 40).coerceIn(15, 50) * 1000)
		}
	}

	private val ctx: Context = home.applicationContext
	private val cfgFile = File(ctx.filesDir, "psrelay-config.json")
	private val defaults: JSONObject = JSONObject(ctx.assets.open("web/default-config.json").bufferedReader().use { it.readText() }).also {
		// v1.69: Windows now defaults to FSR 1.0 (sharper at 1:1). On the TV it
		// stays Standard until FSR has been seen working on a Shield.
		it.optJSONObject("stream")?.put("upscale", "sharp")
	}
	private val lock = Any()
	private var cfg: JSONObject = load()

	/** v1.93: the stream settings for the uploaded summary, without names. */
	val studySettings: JSONObject get() = synchronized(lock) {
		JSONObject(cfg.optJSONObject("stream")?.toString() ?: "{}").apply { PRIVATE_KEYS.forEach { remove(it) } }
	}

	@Volatile private var psnBusy = false
	@Volatile private var connecting = false
	@Volatile private var cancelled = false
	@Volatile var streaming = false
		private set
	private val update = JSONObject().put("status", "idle").put("release", JSONObject.NULL).put("error", "")
	@Volatile private var found: UpdateCheck.Update? = null

	private fun load(): JSONObject = merge(defaults, try { JSONObject(cfgFile.readText()) } catch(e: Exception) { null })

	private var savedFlat: Map<String, String>? = try { flatSettings(cfg) } catch(e: Exception) { null }

	private fun flatSettings(c: JSONObject): Map<String, String>
	{
		val out = sortedMapOf<String, String>()
		for(k in c.keys())
		{
			val v = c.opt(k)
			if(v is JSONObject && k in setOf("stream", "watchdog", "controls"))
				for(k2 in v.keys()) v.opt(k2).let { if(it !is JSONObject && it !is JSONArray) out["$k.$k2"] = if(k2 in PRIVATE_KEYS) "(set)" else "$it" }
			else if(v !is JSONObject && v !is JSONArray)
				out[k] = "$v"
		}
		return out
	}

	private fun save() = synchronized(lock) {
		// v1.93: what changed and what changed it, as the Windows app logs it
		// (9 Dec: the picture fit was back to Stretch and nothing said why).
		val now = flatSettings(cfg)
		val before = savedFlat
		if(before != null)
		{
			val changed = (now.keys + before.keys).filter { now[it] != before[it] }
			if(changed.isNotEmpty())
				Log.i(TAG, "Settings changed (${saveSource}): " + changed.take(30).joinToString(", ") { "$it ${before[it] ?: "-"} -> ${now[it] ?: "-"}" })
		}
		savedFlat = now
		val tmp = File(cfgFile.path + ".tmp")
		tmp.writeText(cfg.toString(1))
		tmp.renameTo(cfgFile)
	}

	private fun configForUi(): JSONObject = synchronized(lock) {
		JSONObject(cfg.toString()).put("limits", JSONObject()
			.put("bitrate", JSONArray(listOf(15, 50))).put("resolutions", JSONArray(listOf(720, 1080))).put("fps", JSONArray(listOf(30, 60))))
	}

	private val consoles get() = cfg.getJSONArray("consoles")

	/** v1.87: the user agreed to share stream logs. v1.92: a real choice, so
	 *  logsAnswered (either answer) is what lets PSRelay be used. */
	val logsConsent get() = synchronized(lock) { cfg.optBoolean("logs_consent", false) }
	val logsAnswered get() = synchronized(lock) { cfg.optBoolean("logs_answered", false) || cfg.optBoolean("logs_consent", false) }

	/** Console names, removed from uploaded logs. */
	val consoleNames: List<String> get() = synchronized(lock) {
		(0 until consoles.length()).flatMap { i -> consoles.getJSONObject(i).let { listOf(it.optString("name"), it.optString("nickname")) } }.filter { it.isNotBlank() }
	}
	private fun ok(vararg kv: Pair<String, Any?>) = JSONObject().put("ok", true).apply { kv.forEach { put(it.first, it.second ?: JSONObject.NULL) } }
	private fun err(message: String, vararg kv: Pair<String, Any?>) = JSONObject().put("ok", false).put("error", message).apply { kv.forEach { put(it.first, it.second) } }

	/** One call from the page: api.<name>(...args). v1.93: what the user did is
	 *  logged (as on Windows), with only plain choices (an index, on/off, a
	 *  mode), never a name, address, PIN or token; polling calls aren't. */
	fun call(name: String, args: JSONArray): Any?
	{
		if(name in UI_ACTIONS)
		{
			val shown = UI_ACTIONS[name].orEmpty().mapNotNull { i ->
				args.opt(i)?.takeIf { it is Boolean || it is Number || (it is String && it.length <= 60) }?.let { "$it" }
			}
			Log.i(TAG, "UI: $name${if(shown.isEmpty()) "" else " (${shown.joinToString(", ")})"}")
			saveSource = name
		}
		return dispatch(name, args)
	}

	@Volatile private var saveSource = "start"

	private fun dispatch(name: String, args: JSONArray): Any? = when(name)
	{
		"get_state" -> JSONObject()
			.put("version", BuildConfig.VERSION_NAME)
			.put("platform", "androidtv")
			.put("config", configForUi())
			.put("chiaki_found", "built-in") // pairing is built into this app
			.put("chiaki_bundled", true)
			.put("registered", JSONArray(registered().mapNotNull { it.serverNickname }))
			.put("streaming", streaming)
			.put("controller", home.controllerInfo())
			.put("notice", "")
		"get_telemetry" -> JSONObject().put("battery", home.controllerInfo())
		"validate_host" -> parseHost(args.optString(0)).let { JSONObject().put("value", it.first ?: JSONObject.NULL).put("error", it.second ?: JSONObject.NULL) }
		"validate_pin" -> parsePin(args.optString(0)).let { JSONObject().put("value", it.first ?: JSONObject.NULL).put("error", it.second ?: JSONObject.NULL) }
		"add_console" -> addConsole(args.optString(0), args.optString(1), args.optString(2))
		"add_psn_console" -> addPsnConsole(args.optString(0), args.optString(1))
		"remove_console" -> synchronized(lock) {
			val i = args.optInt(0, -1)
			if(i in 0 until consoles.length()) { consoles.remove(i); cfg.put("last_console", 0); save() }
			configForUi()
		}
		"set_console_route" -> synchronized(lock) {
			val i = args.optInt(0, -1)
			val route = args.optString(1)
			if(i in 0 until consoles.length() && route in ROUTES)
			{
				val c = consoles.getJSONObject(i)
				if(route != "home" || c.optString("host").isNotEmpty()) { c.put("route", route); save() }
			}
			configForUi()
		}
		// v1.87: the first-launch page about stream logs. Only a yes is saved.
		"set_logs_consent" -> synchronized(lock) {
			val yes = args.opt(0) == true
			cfg.put("logs_consent", yes).put("logs_answered", true); save()
			if(!yes) com.metallic.chiaki.common.LogUpload.clearQueue(home)
			configForUi()
		}
		"quit" -> { home.runOnUiThread { home.finishAffinity() }; true }
		"set_lan_search" -> synchronized(lock) { cfg.put("lan_search", if(args.optBoolean(0)) "yes" else "no"); save(); configForUi() }
		"discover" -> if(cfg.optString("lan_search") != "yes") JSONArray() else JSONArray(discover(null, 2500).also { noteRunning(it) }.map { hostJson(it) })
		"refresh_registered" -> JSONObject().put("registered", JSONArray(registered().mapNotNull { it.serverNickname })).put("chiaki_found", "built-in")
		"pair_console" -> pair(args.optString(0), args.optString(1))
		"save_settings" -> saveSettings(args.optJSONObject(0) ?: JSONObject())
		"apply_settings" -> synchronized(lock) {
			val st = args.optJSONObject(0) ?: JSONObject()
			val cur = cfg.getJSONObject("stream")
			for(k in st.keys()) if(cur.has(k)) cur.put(k, st.opt(k))
			cfg = merge(defaults, cfg); save()
			ok("config" to configForUi())
		}
		"restore_defaults" -> synchronized(lock) {
			cfg.put("stream", JSONObject(defaults.getJSONObject("stream").toString()))
			cfg.put("watchdog", JSONObject(defaults.getJSONObject("watchdog").toString()))
			save()
			ok("config" to configForUi())
		}
		"get_update_state" -> updateState()
		"check_update" -> checkUpdate()
		"install_update" -> installUpdate()
		"connect" -> connect(args.optInt(0, -1), args.optJSONObject(1))
		// v2.3: the game row (GameLibrary.kt; psrelay/core/library.py on Windows)
		"games" -> games(args.optInt(0, -1))
		"games_refresh" -> { refreshGames(true); true }
		"game_detail" -> gameDetail(args.optString(0))
		"game_pin" -> { library.pin(args.optString(0)); true }
		"game_hide" -> { library.hide(args.optString(0)); true }
		"games_unhide" -> { library.unhideAll(); true }
		"disconnect" -> { cancelled = true; true }
		"retry_now" -> { retryNow = true; true }
		"reconnect", "cancel_remap", "close_overlay" -> true
		"psn_state" -> psnState()
		"psn_sign_in" -> psnSignIn()
		"psn_phone_start" -> phoneStart()
		"psn_phone_state" -> synchronized(lock) { phone?.let { JSONObject().put("state", it.state) } ?: JSONObject().put("state", "stopped") }
		"psn_phone_stop" -> { synchronized(lock) { phone?.stop(); phone = null }; true }
		"psn_sign_out" -> { PsnStore.clear(ctx); psnState() }
		"psn_consoles" -> psnConsoles()
		"controller_info" -> JSONObject().put("connected", false)
		// The rest belongs to the Windows app (its engine window, Windows'
		// controller mapping, the GitHub token, the diagnostics file).
		else -> err("That isn't available on Android TV yet.")
	}

	// ---- consoles ----------------------------------------------------------
	private fun registered(): List<RegisteredHost> = runBlocking { getDatabase(ctx).registeredHostDao().getAll().first() }

	private fun addConsole(name: String, host: String, nickname: String): JSONObject = synchronized(lock) {
		val (h, e) = parseHost(host)
		if(h == null)
			return err(e ?: "Enter your console's IP address.")
		val nick = nickname.trim()
		if(nick.isEmpty())
			return err("Pair the console first.")
		consoles.put(JSONObject().put("name", name.ifBlank { nick }.trim().take(40)).put("host", h).put("nickname", nick)
			.put("duid", "").put("refused_res_psn", 0).put("route", "auto"))
		save()
		ok("config" to configForUi())
	}

	private fun addPsnConsole(name: String, duid: String): JSONObject = synchronized(lock) {
		if(PsnStore.load(ctx) == null)
			return err("Sign in to PSN first.")
		val n = name.trim()
		val d = duid.trim()
		if(n.isEmpty() || d.isEmpty())
			return err("That console's PSN details are missing. Search again.")
		val known = (0 until consoles.length()).any { consoles.getJSONObject(it).let { c -> c.optString("duid") == d || c.optString("nickname") == n } }
		if(!known)
		{
			consoles.put(JSONObject().put("name", n.take(40)).put("host", "").put("nickname", n).put("duid", d).put("refused_res_psn", 0).put("route", "auto"))
			save()
		}
		ok("nickname" to n, "config" to configForUi())
	}

	// ---- v2.3: the game row ----------------------------------------------------
	val library by lazy { GameLibrary(ctx) }
	@Volatile private var gamesBusy = false

	private fun consoleName(index: Int): String? = synchronized(lock) { if(index in 0 until consoles.length()) consoles.getJSONObject(index).optString("name") else null }

	private fun games(index: Int): JSONObject
	{
		val name = consoleName(index) ?: return JSONObject().put("source", "none").put("games", JSONArray())
		val row = library.row(name, PsnStore.load(ctx) != null)
		refreshGames(false)
		return row
	}

	/** PSN's list and the row's art, in the background; never during a stream. */
	private fun refreshGames(force: Boolean)
	{
		if(streaming || connecting || gamesBusy || PsnStore.load(ctx) == null)
			return
		if(!force && !library.stale() && !library.needsArt())
			return
		gamesBusy = true
		Thread({
			try
			{
				val acc = PsnStore.fresh(ctx)
				if(acc != null && !streaming) library.refresh(acc.accessToken)
			}
			catch(e: Exception) { Log.w(TAG, "Games: refresh failed: $e") }
			finally { gamesBusy = false; home.emit(JSONObject().put("type", "games")) }
		}, "psrelay-games").start()
	}

	private fun gameDetail(id: String): JSONObject = try
	{
		val acc = if(streaming) null else PsnStore.fresh(ctx)
		if(acc == null) JSONObject().put("latest", "") else library.trophyDetail(id, acc.accessToken)
	}
	catch(e: Exception) { JSONObject().put("latest", "") }

	/** The game each console was running (the row without PSN, and a launch's "already running?"). */
	private fun noteRunning(hosts: List<DiscoveryHost>)
	{
		val list = synchronized(lock) { (0 until consoles.length()).map { consoles.getJSONObject(it) } }
		hosts.forEach { h ->
			if(h.runningAppTitleid.isNullOrEmpty()) return@forEach
			list.filter { it.optString("host") == h.hostAddr }.forEach { library.noteRunning(it.optString("name"), h.runningAppTitleid, h.runningAppName) }
		}
	}

	private fun hostJson(h: DiscoveryHost) = JSONObject().put("host", h.hostAddr).put("name", h.hostName ?: "PS5")
		.put("awake", h.state == DiscoveryHost.State.READY).put("type", h.hostType ?: "")

	/** Consoles that answer within `ms`: on the whole network, or one address. */
	private fun discover(target: String?, ms: Long): List<DiscoveryHost>
	{
		val seen = ConcurrentHashMap<String, DiscoveryHost>()
		val svc = try
		{
			DiscoveryService(DiscoveryServiceOptions(DiscoveryManager.HOSTS_MAX, DiscoveryManager.DROP_PINGS, DiscoveryManager.PING_MS,
				InetSocketAddress(target ?: "255.255.255.255", DiscoveryManager.PORT))) { hosts ->
				hosts.forEach { h -> h.hostAddr?.let { seen[it] = h } }
			}
		}
		catch(e: Exception) { Log.w(TAG, "discovery failed: $e"); return listOf() }
		try
		{
			val end = System.currentTimeMillis() + ms
			while(System.currentTimeMillis() < end && !(target != null && seen.containsKey(target)))
				Thread.sleep(100)
		}
		finally { svc.dispose() }
		return seen.values.toList()
	}

	private fun pair(host: String, pin: String): JSONObject
	{
		val (h, e1) = parseHost(host)
		if(h == null) return err(e1!!)
		val (p, e2) = parsePin(pin)
		if(p == null) return err(e2!!)
		val acc = PsnStore.load(ctx)
			?: return err("Sign in to PSN first: pairing needs your PSN account. Choose Sign In, or Settings → Consoles & Pairing.")
		val log = ChiakiLog(ChiakiLog.Level.ALL.value and ChiakiLog.Level.VERBOSE.value.inv()) { level, text -> Log.i(TAG, ChiakiLog.formatLog(level, text)) }
		val result = CompletableFuture<RegistEvent>()
		val regist = try
		{
			Regist(RegistInfo(com.metallic.chiaki.lib.Target.PS5_1, h, false, null, acc.accountIdBytes, p.toInt()), log) { result.complete(it) }
		}
		catch(e: CreateError) { return err("Couldn't start pairing (${e.errorCode}).") }
		val event = try { result.get(40, TimeUnit.SECONDS) } catch(e: Exception) { regist.stop(); null }
		regist.dispose()
		if(event !is RegistEventSuccess)
			return err("Pairing failed, most likely a wrong or expired code. Get a new code on the PS5 (Link Device) and try again.")
		val rh = RegisteredHost(event.host)
		runBlocking {
			val dao = getDatabase(ctx).registeredHostDao()
			dao.getByMac(MacAddress(event.host.serverMac))?.let { dao.delete(it) }
			dao.insert(rh)
		}
		Log.i(TAG, "Paired with ${rh.serverNickname}")
		return ok("nickname" to (rh.serverNickname ?: h))
	}

	// ---- settings ----------------------------------------------------------
	private fun saveSettings(data: JSONObject): JSONObject = synchronized(lock) {
		for(section in listOf("stream", "watchdog", "controls"))
		{
			val given = data.optJSONObject(section) ?: continue
			val cur = cfg.getJSONObject(section)
			for(k in given.keys()) if(cur.has(k)) cur.put(k, given.opt(k))
		}
		for(k in listOf("accent", "background", "app_icon"))
			if(data.has(k)) cfg.put(k, data.optString(k))
		if(data.optString("lan_search") in setOf("yes", "no"))
			cfg.put("lan_search", data.optString("lan_search"))
		if(data.opt("reduce_motion") is Boolean)
			cfg.put("reduce_motion", data.optBoolean("reduce_motion"))
		data.optJSONObject("custom_mix")?.let { m ->
			val clean = JSONObject()
			for(k in listOf("resolution", "bitrate_mbps", "bitrate_auto", "upscale", "upscale_to"))
				if(m.has(k) && (m.get(k) is Int || m.get(k) is String || m.get(k) is Boolean)) clean.put(k, m.get(k))
			cfg.put("custom_mix", clean)
		}
		if(data.opt("menu_sounds") is Boolean)
			cfg.put("menu_sounds", data.optBoolean("menu_sounds"))
		if(data.optString("on_start") in setOf("home", "connect"))
			cfg.put("on_start", data.optString("on_start"))
		cfg = merge(defaults, cfg)
		save()
		ok("config" to configForUi())
	}

	// ---- updates (GitHub releases, as on Windows) ---------------------------
	private fun updateState(): JSONObject = synchronized(update) {
		JSONObject(update.toString()).put("current", BuildConfig.VERSION_NAME).put("from_source", false).put("has_token", false)
	}

	private fun setUpdate(vararg kv: Pair<String, Any?>)
	{
		synchronized(update) { kv.forEach { update.put(it.first, it.second ?: JSONObject.NULL) } }
		home.emit(updateState().put("type", "update"))
	}

	fun checkUpdate(): JSONObject
	{
		if(update.optString("status") in setOf("checking", "downloading", "installing"))
			return updateState()
		setUpdate("status" to "checking", "error" to "")
		val u = try { UpdateCheck.latest() } catch(e: Exception)
		{
			setUpdate("status" to "error", "error" to "Couldn't reach GitHub to check for updates (${e.message}).")
			return updateState()
		}
		found = u
		if(u != null)
			setUpdate("status" to "available", "release" to JSONObject().put("version", u.version).put("tag", "v${u.version}").put("notes", u.notes).put("size", 0).put("page", ""))
		else
			setUpdate("status" to "current", "release" to null)
		return updateState()
	}

	private fun installUpdate(): JSONObject
	{
		val u = found ?: return err("No update to install. Check for updates first.")
		if(update.optString("status") in setOf("downloading", "installing"))
			return ok()
		setUpdate("status" to "downloading", "progress" to 0.0, "error" to "")
		Thread {
			try
			{
				val file = UpdateCheck.downloadBlocking(ctx, u) { setUpdate("progress" to Math.round(it * 1000) / 1000.0) }
				setUpdate("status" to "installing", "progress" to 1.0)
				home.runOnUiThread { UpdateCheck.install(home, file) }
				// Android's installer takes it from here; if it's cancelled, Install shows again.
				Thread.sleep(3000)
				setUpdate("status" to "available")
			}
			catch(e: Exception) { setUpdate("status" to "error", "error" to "The download failed (${e.message}). Try again.") }
		}.start()
		return ok()
	}

	// ---- PSN -----------------------------------------------------------------
	private fun psnState(): JSONObject
	{
		val acc = PsnStore.load(ctx)
		val o = JSONObject().put("signed_in", acc != null).put("busy", psnBusy)
		if(acc != null)
			o.put("online_id", acc.onlineId).put("account_id", acc.accountIdBase64).put("remote_ready", acc.remoteReady)
		return o
	}

	// v1.89: sign in with a phone (psn/PhoneSignIn.kt), the TV's default way.
	private var phone: com.metallic.chiaki.psn.PhoneSignIn? = null

	private fun phoneStart(): JSONObject = synchronized(lock) {
		phone?.stop()
		phone = null
		val p = try { com.metallic.chiaki.psn.PhoneSignIn(ctx) { err -> synchronized(lock) { phone = null }; psnSignInDone(err) } }
			catch(e: Exception) { return@synchronized JSONObject().put("ok", false).put("error", e.message ?: "Couldn't start the phone sign-in.") }
		phone = p
		JSONObject().put("ok", true).put("url", p.url).put("qr", p.qrDataUrl)
	}

	private fun psnSignIn(): JSONObject
	{
		if(psnBusy)
			return ok()
		psnBusy = true
		home.runOnUiThread { home.openPsnSignIn() }
		return ok()
	}

	/** HomeActivity: Sony's sign-in page closed. */
	fun psnSignInDone(error: String?)
	{
		psnBusy = false
		val acc = PsnStore.load(ctx)
		home.emit(when
		{
			error == null && acc != null -> JSONObject().put("type", "psn").put("status", "signed_in").put("online_id", acc.onlineId)
				.put("account_id", acc.accountIdBase64).put("remote_ready", acc.remoteReady)
			error != null -> JSONObject().put("type", "psn").put("status", "error").put("error", error)
			else -> JSONObject().put("type", "psn").put("status", "cancelled")
		})
	}

	private fun psnConsoles(): JSONObject
	{
		return try
		{
			val acc = PsnStore.fresh(ctx) ?: return JSONObject().put("ok", false).put("consoles", JSONArray())
			JSONObject().put("ok", true).put("consoles", JSONArray(PsnAuth.listConsoles(acc.accessToken).map {
				JSONObject().put("duid", it.duid).put("name", it.name).put("remote_play", it.remotePlay)
			}))
		}
		catch(e: PsnAuth.PsnException) { JSONObject().put("ok", false).put("consoles", JSONArray()).put("error", e.message) }
	}

	// ---- streaming -----------------------------------------------------------
	private fun progress(step: Int, steps: List<String>, detail: String = "")
	{
		if(sessActive)
		{
			// Reconnecting: the reconnecting screen says what's happening.
			watchdog("starting", detail.ifEmpty { steps.getOrElse(step) { "Connecting again" } }, maxOf(1, attempt), 0.0, manual = !lastDrop)
			return
		}
		home.emit(JSONObject().put("type", "progress").put("step", step).put("steps", JSONArray(steps)).put("detail", detail))
	}

	private fun watchdog(state: String, reason: String, recoveries: Int = 0, retryIn: Double = 0.0, manual: Boolean = false) =
		home.emit(JSONObject().put("type", "watchdog").put("state", state).put("reason", reason).put("recoveries", recoveries)
			.put("retry_in", retryIn).put("inbound_kbps", 0).put("manual", manual))

	private fun failed(reason: String)
	{
		connecting = false
		if(sessActive)
			return reconnectOrEnd(reason, drop = true, played = false) // a reconnect attempt failed
		watchdog("failed", reason)
	}

	// ---- auto bitrate (v1.69, the same rules as Windows: AutoBitrate) ---------
	private val autoMbps = HashMap<String, Int>() // this stream's rate per route
	private var sessIndex = -1
	private var sessAway = false

	private fun bitrateFor(stream: JSONObject, console: JSONObject, away: Boolean): Int
	{
		val max = stream.optInt("bitrate_mbps", 40).coerceIn(15, 50)
		if(!stream.optBoolean("bitrate_auto", true))
			return max
		val key = AutoBitrate.learnedKey(away)
		val learned = console.optInt(key, 0)
		val cur = AutoBitrate.startMbps(max, autoMbps[key] ?: learned)
		autoMbps[key] = cur
		Log.i(TAG, "Auto bitrate: asking for $cur Mbps (${if(away) "away" else "home"}, learned ${if(learned > 0) "$learned Mbps" else "nothing yet"}, at most $max)")
		return cur
	}

	private fun learn(key: String, mbps: Int, why: String)
	{
		autoMbps[key] = mbps
		Log.i(TAG, "Auto bitrate: $why")
		synchronized(lock) {
			if(sessIndex in 0 until consoles.length())
			{
				consoles.getJSONObject(sessIndex).put(key, mbps)
				save()
			}
		}
	}

	private fun streamMax(): Pair<Int, Boolean> = synchronized(lock) {
		val st = cfg.getJSONObject("stream")
		st.optInt("bitrate_mbps", 40).coerceIn(15, 50) to st.optBoolean("bitrate_auto", true)
	}

	private fun autoAfterDrop()
	{
		val (max, auto) = streamMax()
		val key = AutoBitrate.learnedKey(sessAway)
		val cur = autoMbps[key] ?: return
		if(!auto) return
		val measured = sessMeasuredMbps
		if(!sessGradual)
		{
			Log.i(TAG, "Auto bitrate: the stream dropped at $cur Mbps after a sudden cliff, not loss that built up: reconnecting at the same rate")
			return
		}
		val new = AutoBitrate.afterDrop(cur, max, measured)
		if(new != cur)
			learn(key, new, "the stream dropped at $cur Mbps" + (if(measured > 0) " (it carried at most ${"%.1f".format(measured)} Mbps)" else "") + ": reconnecting at $new Mbps")
	}

	private fun autoAfterStream()
	{
		val (max, auto) = streamMax()
		val key = AutoBitrate.learnedKey(sessAway)
		val cur = autoMbps[key] ?: return
		if(!auto) return
		val (new, why) = AutoBitrate.afterStream(cur, max, sessPlayedS, sessUnrepaired, sessDrops)
		if(why.isNotEmpty())
			learn(key, new, why)
	}

	// ---- reconnecting (v1.69: as on Windows, the reconnecting screen, not a black stream)
	@Volatile private var sessActive = false // a stream played (or its first connect is being retried) and hasn't ended for good
	/** v1.80: a picture has shown in this session (Windows' watchdog _ever_streamed). */
	@Volatile private var sessEverPlayed = false
	@Volatile private var retryNow = false
	private var sessPlayedS = 0.0
	private var sessUnrepaired = 0L
	private var sessGradual = true // the last stream's loss built up before it dropped (not a sudden cliff)
	private var sessMeasuredMbps = 0.0 // the last stream's busiest 5 s in its last 2 minutes (auto bitrate)
	private var connectFails = 0 // reconnect attempts in a row after a drop that never played (v1.71)
	private var sessDrops = 0
	private var attempt = 0
	private var lastDrop = true
	private val faultTimes = ArrayList<Long>()
	/** v1.71: when PSRelay refreshed this stream itself to restore the PS5's bitrate (elapsedRealtime). */
	private val refreshTimes = ArrayList<Long>()

	/** A drop, the stream menu's Reconnect, or a reconnect attempt that failed:
	 *  connect again after the watchdog's back-off, or give up after
	 *  max_recoveries within recovery_window_s (Settings, as on Windows). */
	private fun reconnectOrEnd(reason: String, drop: Boolean, played: Boolean)
	{
		val wd = synchronized(lock) { cfg.optJSONObject("watchdog") }
		val max = wd?.optInt("max_recoveries", 3) ?: 3
		val windowMs = ((wd?.optDouble("recovery_window_s", 120.0) ?: 120.0) * 1000).toLong()
		val now = android.os.SystemClock.elapsedRealtime()
		lastDrop = drop
		var delayMs = 0L
		if(drop && !played && max > 0 && sessEverPlayed && faultTimes.isNotEmpty())
		{
			// v1.71, as on Windows (core/watchdog.py, CONNECT_RETRIES): a
			// reconnect attempt after a drop that failed before the picture
			// (PSN registration, no answer to the hole punch) has its own
			// allowance, and through PSN waits 15, 30, 45 s: back-to-back PSN
			// sessions left the PS5 unable to answer (6 Dec).
			connectFails++
			if(connectFails > maxOf(CONNECT_RETRIES, max, if(sessAway) PSN_CONNECT_ATTEMPTS else 0))
				return endSession(reason = "$reason. Gave up after $connectFails tries to reconnect.")
			attempt = faultTimes.size + connectFails
			delayMs = minOf(8000L, 1000L shl (connectFails - 1))
			if(sessAway)
				delayMs = maxOf(delayMs, minOf(PSN_CONNECT_RETRY_MAX_MS, PSN_CONNECT_RETRY_MS * connectFails))
			Log.i(TAG, "Reconnecting in ${delayMs / 1000.0} s: $reason")
			watchdog("recovering", reason, attempt, delayMs / 1000.0, manual = false)
			return reconnectAfter(delayMs)
		}
		if(played)
			connectFails = 0
		if(drop)
		{
			// Only once the stream has played do old faults age out (as on
			// Windows): while still connecting every failed attempt counts.
			if(sessEverPlayed)
				faultTimes.removeAll { now - it >= windowMs }
			val cap = if(sessAway && !played && max > 0) maxOf(max, PSN_CONNECT_ATTEMPTS) else max // v1.76, as on Windows
			if(faultTimes.size >= cap)
				return endSession(reason = "$reason. Gave up after ${faultTimes.size} reconnects.")
			faultTimes.add(now)
			attempt = faultTimes.size
			if(played)
			{
				sessDrops++
				autoAfterDrop() // before connecting again: the reconnect asks for less
			}
			delayMs = minOf(8000L, 1000L shl (attempt - 1))
		}
		else
			attempt = 0
		if(sessAway)
			delayMs = maxOf(delayMs, minOf(12000L, PSN_SETTLE_MS * maxOf(1, attempt))) // 4, 8, 12, 12 s, as on Windows
		Log.i(TAG, "Reconnecting in ${delayMs / 1000.0} s: $reason")
		val refresh = reason == com.metallic.chiaki.stream.StreamActivity.REFRESH_REASON
		watchdog("recovering", if(drop || refresh) reason else "Reconnecting as you asked", attempt, delayMs / 1000.0, manual = !drop) // manual: as Windows shows a refresh
		reconnectAfter(delayMs)
	}

	private fun reconnectAfter(delayMs: Long)
	{
		connecting = true
		retryNow = false
		val index = sessIndex
		// v1.86, as on Windows (watchdog.py, core/linecheck.py): is this TV's own
		// internet losing packets? Checked during the wait; from the 2nd
		// reconnect on the try waits for the answer, and while the line is
		// lossy the user is told and the waits grow (15, 30, 60 s).
		fun startCheck() = java.util.concurrent.FutureTask { LineCheck.measure() }.also { Thread(it, "psrelay-linecheck").start() }
		val firstCheck = if(sessActive && lastDrop) startCheck() else null
		val tries = attempt
		Thread({
			val end = android.os.SystemClock.elapsedRealtime() + delayMs
			while(android.os.SystemClock.elapsedRealtime() < end && !cancelled && !retryNow)
				Thread.sleep(100)
			var pending = firstCheck
			var lineWaits = 0
			while(pending != null && !cancelled && !retryNow)
			{
				val pct = try
				{
					if(tries >= 2 || lineWaits > 0) pending.get(10, java.util.concurrent.TimeUnit.SECONDS)
					else if(pending.isDone) pending.get() else null
				}
				catch(e: Exception) { null }
				if(!LineCheck.lossy(pct))
					break
				val wait = LineCheck.WAITS_MS[minOf(lineWaits, LineCheck.WAITS_MS.size - 1)]
				lineWaits++
				Log.i(TAG, "Internet check: $pct% of queries to public DNS unanswered: waiting ${wait / 1000} s before reconnecting")
				watchdog("recovering", LineCheck.message(pct!!, wait), tries, wait / 1000.0, manual = false)
				val until = android.os.SystemClock.elapsedRealtime() + wait
				pending = null
				while(android.os.SystemClock.elapsedRealtime() < until && !cancelled && !retryNow)
				{
					if(pending == null && android.os.SystemClock.elapsedRealtime() >= until - 7000)
						pending = startCheck() // checked again just before the next try
					Thread.sleep(100)
				}
			}
			val console = synchronized(lock) { if(index in 0 until consoles.length()) JSONObject(consoles.getJSONObject(index).toString()) else null }
			if(cancelled || console == null)
			{
				connecting = false
				return@Thread endSession(null)
			}
			runConnectGuarded(index, console)
		}, "psrelay-reconnect").start()
	}

	/** The stream is over for good: learn from it, and tell the page. */
	private fun endSession(reason: String?)
	{
		connecting = false
		val everPlayed = sessEverPlayed
		if(everPlayed)
			autoAfterStream()
		sessActive = false
		sessEverPlayed = false
		sessPlayedS = 0.0
		sessUnrepaired = 0
		sessDrops = 0
		attempt = 0
		connectFails = 0 // v1.80: it carried over into the next stream's reconnects
		faultTimes.clear()
		refreshTimes.clear()
		if(!everPlayed)
		{
			// v1.80: the first connect's retries ran out (or you cancelled them):
			// the connecting screen says why, as on Windows, not a stream summary.
			if(reason != null) watchdog("failed", reason) else watchdog("stopped", "Stream ended")
			return
		}
		if(reason != null)
			home.emit(JSONObject().put("type", "notice").put("text", reason).put("level", "warn").put("long", true))
		progress(lastSteps.size - 1, lastSteps)
		home.emit(JSONObject().put("type", "stream_mode").put("on", true).put("in_app", false))
		home.emit(JSONObject().put("type", "stream_mode").put("on", false))
		watchdog("stopped", reason ?: "Stream ended")
	}

	private fun runConnectGuarded(index: Int, console: JSONObject)
	{
		try { runConnect(index, console) }
		catch(e: Exception) { Log.e(TAG, "connect failed", e); failed("Couldn't connect: ${e.message}") }
		finally
		{
			if(cancelled && !streaming && connecting)
			{
				connecting = false
				if(sessActive) endSession(null)
			}
		}
	}

	/** v1.86: the TV can show HDR10 (a TV switches to HDR for HDR content by
	 *  itself; one that can't shows a tone-mapped, duller picture). */
	private fun screenHdr(): Boolean = try
	{
		@Suppress("DEPRECATION")
		val d = (ctx.getSystemService(Context.DISPLAY_SERVICE) as android.hardware.display.DisplayManager).getDisplay(android.view.Display.DEFAULT_DISPLAY)
		d.hdrCapabilities?.supportedHdrTypes?.contains(android.view.Display.HdrCapabilities.HDR_TYPE_HDR10) == true
	}
	catch(e: Exception) { true } // can't tell: keep what was asked

	/** v2.3: the game picked on the row ({id, name, home_pos}), opened after the picture is up. */
	@Volatile private var launchGame: JSONObject? = null

	private fun connect(index: Int, game: JSONObject? = null): JSONObject
	{
		if(connecting || streaming)
			return err("A stream is already running.")
		if(!logsAnswered)
			return err("Answer the stream logs question first (PSRelay's first page).")
		val console = synchronized(lock) {
			if(index !in 0 until consoles.length())
				return err("Pick a console first.")
			cfg.put("last_console", index)
			save()
			JSONObject(consoles.getJSONObject(index).toString())
		}
		connecting = true
		cancelled = false
		launchGame = game?.takeIf { it.optString("name").isNotEmpty() }
		sessIndex = index
		sessActive = false
		sessEverPlayed = false
		connectFails = 0
		attempt = 0
		faultTimes.clear()
		autoMbps.clear()
		Thread({ runConnectGuarded(index, console) }, "psrelay-connect").start()
		return ok()
	}

	private fun runConnect(index: Int, console: JSONObject)
	{
		val host = console.optString("host")
		val route = console.optString("route", "auto")
		val nickname = console.optString("nickname")
		val reg = registered().firstOrNull { it.serverNickname == nickname }
		val stream = synchronized(lock) { JSONObject(cfg.getJSONObject("stream").toString()) }
		val base = videoProfile(stream).let { p ->
			// v1.86, as on Windows: HDR asked for, but this screen isn't showing
			// HDR: ask the PS5 for SDR (a tone-mapped HDR10 stream looked duller).
			if(p.codec == Codec.CODEC_H265_HDR && !screenHdr()) { Log.i(TAG, "HDR asked for, but this screen isn't in HDR: asking the PS5 for SDR (HEVC)"); p.copy(codec = Codec.CODEC_H265) } else p
		}
		val profileFor = { away: Boolean -> base.copy(bitrate = bitrateFor(stream, console, away) * 1000) }
		val picture = com.metallic.chiaki.stream.PictureSettings.fromStream(stream)
		progress(0, STEPS)
		progress(1, STEPS)
		progress(2, STEPS)
		var home_ = host.isNotEmpty() && reg != null && route != "psn"
		var answer: DiscoveryHost? = null
		if(home_)
		{
			answer = discover(host, 2000).firstOrNull()
			// Not on this network: through PSN instead, if it can (as on Windows).
			if(answer == null && route == "auto" && PsnStore.load(ctx)?.remoteReady == true)
				home_ = false
		}
		if(cancelled) return
		// v2.3: what the console was doing decides what may be pressed (stream/LaunchAssist.kt)
		launchGame?.let { g ->
			g.put("woke", if(home_) answer?.state == DiscoveryHost.State.STANDBY else JSONObject.NULL)
			g.put("running", if(home_ && answer?.state == DiscoveryHost.State.READY) answer?.runningAppName ?: "" else "")
		}
		if(home_)
		{
			progress(3, STEPS)
			if(answer?.state == DiscoveryHost.State.STANDBY)
			{
				progress(3, STEPS, "Waking it from rest mode…")
				val key = reg!!.rpRegistKey.let { k -> k.copyOfRange(0, k.indexOfFirst { it == 0.toByte() }.let { if(it >= 0) it else k.size }) }
				val credential = String(key, StandardCharsets.UTF_8).toULongOrNull(16)
				if(credential != null)
					DiscoveryService.wakeup(null, host, credential, true)
				val end = System.currentTimeMillis() + 45_000
				while(System.currentTimeMillis() < end && !cancelled)
				{
					if(discover(host, 1500).firstOrNull()?.state == DiscoveryHost.State.READY)
						break
				}
			}
			if(cancelled) return
			progress(4, STEPS)
			launch(ConnectInfo(true, host, reg!!.rpRegistKey, reg.rpKey, profileFor(false)), picture)
			return
		}
		// Through PSN, as the Windows engine does it (engine/psrelay_engine.c).
		home.emit(JSONObject().put("type", "route").put("mode", "away"))
		progress(3, AWAY_STEPS)
		val acc = try { PsnStore.fresh(ctx) } catch(e: PsnAuth.PsnException) { return failed(e.message ?: "PSN sign-in failed.") }
		if(acc == null || !acc.remoteReady)
			return failed(if(host.isNotEmpty()) "Your PS5 didn't answer on this network. To play it from anywhere, sign in to PSN in Settings → Consoles & Pairing."
				else "Sign in to PSN in Settings → Consoles & Pairing to play this console.")
		var duid = console.optString("duid")
		if(duid.isEmpty())
		{
			// Paired at home: find it on the PSN account by its name, once.
			duid = try { PsnAuth.listConsoles(acc.accessToken).firstOrNull { it.name == nickname || it.name == console.optString("name") }?.duid ?: "" }
				catch(e: PsnAuth.PsnException) { "" }
			if(duid.isEmpty())
				return failed("Your PS5 didn't answer on this network, and it wasn't found on your PSN account. Check it's on and Remote Play is enabled.")
			synchronized(lock) { if(index < consoles.length() && consoles.getJSONObject(index).optString("nickname") == nickname) { consoles.getJSONObject(index).put("duid", duid); save() } }
		}
		if(cancelled) return
		progress(4, AWAY_STEPS, "Through PSN this can take up to a minute")
		launch(ConnectInfo(true, host, reg?.rpRegistKey ?: ByteArray(SESSION_KEY_SIZE), reg?.rpKey ?: ByteArray(SESSION_KEY_SIZE), profileFor(true),
			psnToken = acc.accessToken, psnDuid = duid, psnAccountId = acc.accountIdBytes), picture)
	}

	private var lastSteps = STEPS

	private fun launch(info: ConnectInfo, picture: com.metallic.chiaki.stream.PictureSettings)
	{
		lastSteps = if(info.psnToken != null) AWAY_STEPS else STEPS
		sessAway = info.psnToken != null
		streaming = true
		connecting = false
		if(sessActive)
			watchdog("streaming", "Streaming") // the reconnecting screen closes; the stream covers it
		val refreshNotBefore = com.metallic.chiaki.stream.TargetRecovery.notBefore(refreshTimes)
		// v2.3: the game to open goes with the first session only (a reconnect never presses again)
		val game = launchGame?.toString(); launchGame = null
		home.runOnUiThread { home.startStream(info, picture, refreshNotBefore, game) }
	}

	/** HomeActivity: the stream screen closed. */
	fun streamEnded(end: StreamEnd)
	{
		streaming = false
		connecting = false
		if(end.played)
		{
			sessActive = true
			sessEverPlayed = true
			sessPlayedS += end.playedS
			sessUnrepaired += end.unrepaired
			sessMeasuredMbps = end.measuredMbps
			sessGradual = end.gradual
			if(end.refresh)
			{
				refreshTimes.add(android.os.SystemClock.elapsedRealtime())
				Log.i(TAG, "Auto refresh ${refreshTimes.size}/${com.metallic.chiaki.stream.TargetRecovery.MAX_REFRESHES}: the PS5 kept its bitrate low")
			}
		}
		// A drop or Reconnect, or a reconnect attempt that never played.
		if(sessActive && !cancelled && (end.reconnect || (!end.played && end.reason != null)))
			return reconnectOrEnd(end.reason ?: "The stream dropped", drop = end.drop || !end.played, played = end.played)
		if(sessActive)
			return endSession(null)
		if(end.reason != null && !cancelled)
		{
			// v1.80: a first connect that failed (the PS5 didn't answer through
			// PSN, the hole punch, the registration) is tried again, as Windows'
			// watchdog does: through PSN 5 more times, 4, 8, then 12 s apart; at
			// home Settings' max reconnects. Before, the TV gave up at once,
			// while about 60% of PSN connects failed on 7 Dec.
			sessActive = true
			return reconnectOrEnd(end.reason, drop = true, played = false)
		}
		if(end.reason != null)
			failed(end.reason)
		else
			watchdog("stopped", "Stream ended")
	}
}
