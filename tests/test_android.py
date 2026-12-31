"""v1.63: PSRelay for Android TV (android/). The APK is built and start-up
tested in CI (.github/workflows/android.yml); these check that the pieces
stay wired together."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "android" / "app"
SRC = APP / "src" / "main"
KT = SRC / "java" / "com" / "metallic" / "chiaki"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def test_the_apk_uses_psrelays_patched_libchiaki():
    script = read(ROOT / "scripts" / "build_android.sh")
    assert "python3 scripts/patch_libchiaki.py" in script
    # Same libchiaki version as the Windows engine.
    engine = read(ROOT / "scripts" / "build_engine.sh")
    ref = re.search(r'CHIAKI_REF="\$\{CHIAKI_REF:-(v[\d.]+)\}"', script).group(1)
    assert ref in engine
    # The start-up test checks the patches are really in the library.
    assert "PSRelay: launch spec" in read(ROOT / "scripts" / "android_smoketest.sh")
    assert "PSRelay: launch spec" in read(ROOT / "scripts" / "patch_libchiaki.py")


def test_app_identity_and_tv_launcher():
    gradle = read(APP / "build.gradle")
    assert 'applicationId "io.psrelay.tv"' in gradle
    assert "psrelayVersion" in gradle
    manifest = read(SRC / "AndroidManifest.xml")
    assert "android.intent.category.LEANBACK_LAUNCHER" in manifest
    assert 'android:banner="@mipmap/atv_banner"' in manifest
    assert (SRC / "res" / "mipmap-xxxhdpi" / "atv_banner.png").exists()
    assert '<string name="app_name">PSRelay</string>' in read(SRC / "res" / "values" / "strings.xml")


def test_decoder_asks_for_low_latency_and_logs_it():
    dec = read(SRC / "cpp" / "video-decoder.c")
    for key in ('"low-latency", 1', '"priority", 0', '"operating-rate"'):
        assert key in dec
    assert "PSRelay video decoder: %s" in dec


def test_defaults_match_windows():
    prefs = read(KT / "common" / "Preferences.kt")
    assert "val resolutionDefault = Resolution.RES_1080P" in prefs
    assert "val fpsDefault = FPS.FPS_60" in prefs
    assert "val codecDefault = Codec.CODEC_H265" in prefs
    assert "const val bitrateDefault = 40000" in prefs


def test_in_stream_menu_hold_options_and_end_asks_first():
    menu = read(KT / "stream" / "StreamMenu.kt")
    assert "const val HOLD_MS = 600L" in menu
    assert "SONY_VENDOR_ID = 0x054C" in menu
    # v2.40: "End the stream?" with Keep playing first, as on Windows, and End and rest.
    assert menu.index("Row(End.KEEP") < menu.index("Row(End.END") < menu.index("Row(End.REST")
    act = read(KT / "stream" / "StreamActivity.kt")
    assert "KeyEvent.KEYCODE_BUTTON_START" in act and "postDelayed(openMenuRunnable, StreamMenu.HOLD_MS)" in act
    assert "StreamMenu.Item.END -> { dialog.dismiss(); askEnd(false) }" in act
    assert "chiaki_session_goto_bed" in read(SRC / "cpp" / "chiaki-jni.c")
    # Back opens the menu; it doesn't end the stream.
    assert "onBackPressedDispatcher.addCallback(this) { showStreamMenu() }" in act


def test_psn_sign_in_matches_windows():
    kt = read(KT / "psn" / "PsnAuth.kt")
    from psrelay.core import psn

    assert f'CLIENT_ID = "{psn.CLIENT_ID}"' in kt
    assert f'REDIRECT_URI = "{psn.REDIRECT_URI}"' in kt
    assert f'SCOPE = "{psn.SCOPE}"' in kt
    assert "PsnSignInActivity" in read(SRC / "AndroidManifest.xml")


def test_update_check_finds_the_apk_the_release_uploads():
    kt = read(KT / "update" / "UpdateCheck.kt")
    from psrelay.core import updater

    assert f'REPO = "{updater.REPO}"' in kt
    # build_android.sh names the APK, release.yml uploads it, UpdateCheck looks for it.
    script = read(ROOT / "scripts" / "build_android.sh")
    assert 'OUT="dist/PSRelay-v$VERSION-androidtv.apk"' in script
    assert 'OUT="dist/PSRelay-v$VERSION-androidtv-debug.apk"' in script
    debug_re, release_re = (re.compile(p, re.I) for p in re.findall(r'Regex\("""(\^PSRelay.+?)"""', kt))
    assert release_re.match("PSRelay-v1.63-androidtv.apk") and not release_re.match("PSRelay-v1.63-androidtv-debug.apk")
    assert debug_re.match("PSRelay-v1.63-androidtv-debug.apk") and not debug_re.match("PSRelay-v1.63-androidtv.apk")
    release = read(ROOT / ".github" / "workflows" / "release.yml")
    assert "uses: ./.github/workflows/android.yml" in release and "needs: android" in release
    assert "android-apk/*.apk" in release
    assert "REQUEST_INSTALL_PACKAGES" in read(SRC / "AndroidManifest.xml")


def test_windows_updater_ignores_the_apk():
    from psrelay.core import updater

    assert not updater.ASSET_RE.match("PSRelay-v1.63-androidtv.apk")


def test_no_class_name_in_xml_is_relative_to_the_app_id():
    # The app ID (io.psrelay.tv) differs from the code's package
    # (com.metallic.chiaki), so ".main.X" in a layout resolves to the wrong
    # class and crashes on start (caught by CI's start-up test, v1.63).
    for xml in (SRC / "res").rglob("*.xml"):
        text = read(xml)
        assert not re.search(r'(layout_behavior|android:fragment|class)="\.', text), xml


# ---- v1.65: the Windows home screen on Android TV ---------------------------
HOME = KT / "home"


def test_the_tv_home_screen_is_the_windows_page():
    manifest = read(SRC / "AndroidManifest.xml")
    i = manifest.index("com.metallic.chiaki.home.HomeActivity")
    assert "LEANBACK_LAUNCHER" in manifest[i:i + 700] and "android.intent.category.LAUNCHER" in manifest[i:i + 700]
    assert manifest.count("LEANBACK_LAUNCHER") == 1
    act = read(HOME / "HomeActivity.kt")
    assert 'PAGE = "file:///android_asset/web/index.html"' in act
    assert 'addJavascriptInterface(Native(), "PSRelayNative")' in act
    # build_android.sh puts the page and the Windows defaults into the APK.
    script = read(ROOT / "scripts" / "build_android.sh")
    assert 'cp -r psrelay/ui/web/. "$WEB/"' in script and "asdict(AppConfig())" in script and "default-config.json" in script
    bridge = read(ROOT / "psrelay" / "ui" / "web" / "bridge.js")
    assert "window.PSRelayNative.call(name, JSON.stringify(args), id)" in bridge and "__psrReply" in bridge


def test_every_call_the_page_makes_is_answered_or_declared_windows_only():
    page = read(ROOT / "psrelay" / "ui" / "web" / "app.js")
    called = set(re.findall(r"api\.(\w+)\(", page))
    api = read(HOME / "PsrApi.kt")
    block = api[api.index("fun call("):api.index("// ---- consoles")]
    flat = {n for names in re.findall(r'^\t\t((?:"\w+"(?:, )?)+) ->', block, re.M) for n in re.findall(r'"(\w+)"', names)}
    assert {"get_state", "connect", "pair_console", "psn_sign_in", "reconnect", "retry_now"} <= flat
    windows_only = {"set_fullscreen", "run_hw_check", "diagnostics_save", "set_token_from_clipboard", "clear_token", "try_controller", "screen_and_mics", "show_report", "remember",
                    "login_pin"}  # the TV asks in its own window
    missing = called - flat - windows_only
    assert not missing, missing
    # Windows-only calls are behind PC-only rows (pc: true), hidden on TV.
    for row in ("diagnostics", "update_access", "fullscreen", "vibration", "light_bar", "mic_check", "mic_device"):
        assert re.search(r'\{ pc: true,[^\n]*key: "%s"' % row, page), row


def test_connect_steps_and_psn_match_windows():
    from psrelay.core import psn
    from psrelay.core.runner import StreamSession

    api = read(HOME / "PsrApi.kt")
    for steps, name in ((StreamSession.STEPS, "STEPS"), (StreamSession.AWAY_STEPS, "AWAY_STEPS")):
        assert f"val {name} = listOf(" + ", ".join(f'"{s}"' for s in steps) + ")" in api
    auth = read(KT / "psn" / "PsnAuth.kt")
    assert f'DUID_PREFIX = "{psn.DUID_PREFIX}"' in auth
    assert f'DEVICE_LIST_URL = "{psn.DEVICE_LIST_URL}"' in auth
    assert "PsnAuth.authorizeUrl(duid)" in read(KT / "psn" / "PsnSignInActivity.kt")
    # Tokens are stored encrypted with an Android Keystore key, never in plain prefs.
    store = read(KT / "psn" / "PsnStore.kt")
    assert '"AndroidKeyStore"' in store and "AES/GCM/NoPadding" in store
    assert "refresh_token" not in store


def test_psn_connect_follows_the_windows_engine():
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    engine = read(ROOT / "engine" / "psrelay_engine.c")
    # v1.73: router discovery (UPnP) runs alongside the PSN session create and
    # is waited for before the offer, which needs its result.
    for src, upnp, done in ((jni[jni.index("static void *psrelay_psn_thread_func"):], "psrelay_upnp_thread_func, hp)", "chiaki_thread_join(&upnp_thread"),
                            (engine[engine.index("static DWORD WINAPI session_thread"):], "upnp_thread_func, holepunch", "WaitForSingleObject(upnp_thread")):
        order = [upnp, "chiaki_holepunch_session_create(", done, "holepunch_session_create_offer",
                 "chiaki_holepunch_session_start(", "chiaki_holepunch_session_punch_hole(", "chiaki_session_start("]
        pos = [src.index(f) for f in order]
        assert pos == sorted(pos)
    for src, fn in ((jni, "static void *psrelay_upnp_thread_func"), (engine, "static DWORD WINAPI upnp_thread_func")):
        body = src[src.index(fn):]
        assert "chiaki_holepunch_upnp_discover(" in body[:body.index("\n}\n")]
    assert "chiaki_holepunch_main_thread_cancel(session->holepunch, true)" in jni
    assert "connect_info.holepunch_session = session->holepunch" in jni
    kt = read(KT / "lib" / "Chiaki.kt")
    for field in ("val psnToken: String? = null", "val psnDuid: String? = null", "val psnAccountId: ByteArray? = null"):
        assert field in kt


def test_pc_only_settings_are_hidden_on_tv_and_the_rest_stays():
    page = read(ROOT / "psrelay" / "ui" / "web" / "app.js")
    assert '!(row.pc && S.platform === "androidtv")' in page
    for key in ("resolution", "fps", "bitrate_mbps", "codec", "fit", "lan_search", "accent", "background", "software_update", "reset"):
        assert re.search(r'\{ (group: "\w+", )?key: "%s"' % key, page), key


# ---- v1.66: fixes from the first Shield try of v1.65 ------------------------
def test_psn_https_has_ca_certificates():
    # v1.65 on the Shield: "Couldn't connect to your PS5 through PSN" within
    # 2 s. libcurl (holepunch.c) had no CA certificates on Android.
    assert '"-DCURL_CA_FALLBACK=ON"' in read(APP / "build.gradle")
    ca = read(KT / "common" / "CaBundle.kt")
    assert 'KeyStore.getInstance("AndroidCAStore")' in ca and 'Os.setenv("SSL_CERT_FILE"' in ca
    assert "Os.setenv(ENV, path, true)" in ca
    for act in (KT / "home" / "HomeActivity.kt", KT / "stream" / "StreamActivity.kt"):
        assert "CaBundle.install(this)" in read(act), act
    # CI's emulator makes a real HTTPS request to Sony through libcurl.
    assert 'grep -q "PSRelay TLS check: ok" logcat.txt' in read(ROOT / "scripts" / "android_smoketest.sh")
    assert "psrelayTlsCheck" in read(SRC / "cpp" / "chiaki-jni.c")


def test_psn_failures_say_which_error():
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    i = jni.index("psrelay_psn_thread_func")
    assert "chiaki_error_string(err)" in jni[i:i + 4000]


def test_tv_page_is_laid_out_at_1080p_and_no_touch_controls_in_the_stream():
    html = read(ROOT / "psrelay" / "ui" / "web" / "index.html")
    assert 'if (window.PSRelayNative) document.querySelector(\'meta[name="viewport"]\').setAttribute("content", "width=1920' in html
    act = read(KT / "home" / "HomeActivity.kt")
    assert "useWideViewPort = true" in act and "loadWithOverviewMode = true" in act
    stream = read(KT / "stream" / "StreamActivity.kt")
    assert "FEATURE_TOUCHSCREEN" in stream and "viewModel.setOnScreenControlsEnabled(false)" in stream
    assert "if(noTouch)\n\t\t\treturn" in stream


# ---- v1.67: the Windows engine's recovery, decode queue and FSR on Android ----
ENGINE = ROOT / "engine" / "psrelay_engine.c"


def _c_string(src: str, name: str) -> str:
    import ast
    body = re.search(r"static const char " + name + r"\[\] =\n(.*?);\n", src, re.S).group(1)
    return "".join(ast.literal_eval('"' + p + '"') for p in re.findall(r'"((?:[^"\\]|\\.)*)"', body))


def test_smart_recovery_is_the_windows_decision_unchanged():
    block = lambda s: re.search(r"// HOLD_DECIDE_BEGIN.*?// HOLD_DECIDE_END", s, re.S).group(0)
    assert block(read(SRC / "cpp" / "hold-decide.h")) == block(read(ENGINE))
    # v1.71: keyframes while frames arrive but none can be decoded, the same rule.
    watch = lambda s: re.search(r"// PICTURE_WATCH_BEGIN.*?// PICTURE_WATCH_END", s, re.S).group(0)
    assert watch(read(SRC / "cpp" / "hold-decide.h")) == watch(read(ENGINE))
    assert "picture_watch(&p->watch," in read(SRC / "cpp" / "video-decoder.c") and "psrelay_frames_seen" in read(SRC / "cpp" / "video-decoder.c")
    dec = read(SRC / "cpp" / "video-decoder.c")
    assert '#include "hold-decide.h"' in dec and "hold_decide(&p->hold," in dec
    # Same caps as Windows (v1.84: 100 ms, 250 ms on Strong; defined in the shared block).
    assert "level >= 2 ? HOLD_CAP_STRONG : HOLD_CAP_SMART" in dec and "cfg.recovery >= 2 ? HOLD_CAP_STRONG : HOLD_CAP_SMART" in read(ENGINE)
    assert "#define HOLD_CAP_SMART 100.0" in read(ENGINE)
    # Hidden pictures are dropped, never drawn.
    assert "render = false;" in dec
    # Settings → Recovery reaches the decoder.
    assert "sessionSetRecovery" in read(SRC / "cpp" / "chiaki-jni.c")
    assert "session.setRecovery(recovery)" in read(KT / "session" / "StreamSession.kt")


def test_network_thread_never_waits_for_the_decoder():
    dec = read(SRC / "cpp" / "video-decoder.c")
    sample = dec[dec.index("bool android_chiaki_video_decoder_video_sample"):dec.index("static void *psrelay_input_thread_func(void *user)\n{")]
    assert "AMediaCodec_dequeueInputBuffer" not in sample and "codec_mutex" not in sample
    # v2.17: the queue limits come from the engine's own block (hold-decide.h),
    # see test_decode_flush_rule_is_the_windows_rule_shared.
    assert '#include "hold-decide.h"' in dec


def test_removing_the_surface_does_not_deadlock():
    # Upstream locked codec_mutex twice when the stream screen went away.
    dec = read(SRC / "cpp" / "video-decoder.c")
    kill = dec[dec.index("static void kill_decoder_locked"):dec.index("void android_chiaki_video_decoder_fini")]
    assert kill.index("chiaki_mutex_unlock(&decoder->codec_mutex)") < kill.index("chiaki_mutex_lock(&decoder->codec_mutex)")
    surf = dec[dec.index("void android_chiaki_video_decoder_set_surface"):]
    assert "kill_decoder_locked(decoder);" in surf and "\t\treturn;\n\t}\n\n\tif(decoder->codec)" not in surf


def test_fsr_is_the_windows_shader_code():
    eng = read(ENGINE)
    shaders = read(KT / "stream" / "FsrShaders.kt")
    raw = lambda name: re.search(r'const val ' + name + r' = """(.*?)"""', shaders, re.S).group(1)
    assert raw("RCAS") == _c_string(eng, "rcas_body")
    easu = "".join(l + "\n" for l in _c_string(eng, "easu_glsl").splitlines() if not l.startswith("//!"))
    assert raw("EASU") == easu
    r = read(KT / "stream" / "FsrRenderer.kt")
    # Windows' settings: SHARPNESS = 2^-stops, DENOISE the grain filter; EASU only when upscaling.
    assert '"#define SHARPNESS %.6f\\n#define DENOISE %d\\n", 2.0.pow(-sharpnessStops.toDouble())' in r
    assert "upscale = outW > videoW || outH > videoH" in r
    assert "EGL14.eglSwapInterval(display, 0)" in r
    act = read(KT / "stream" / "StreamActivity.kt")
    assert "holder.setFixedSize(w, h)" in act and "physicalWidth" in act


def test_fsr_output_size_rules():
    # FsrRenderer.outputSize, mirrored: the TV's height, capped by Upscale to, never below the stream.
    r = read(KT / "stream" / "FsrRenderer.kt")
    assert 'when(upscaleTo) { "1440", "2160" -> 1440; else -> screenLines }' in r
    assert "minOf(screenLines, cap).coerceAtLeast(videoH)" in r


def test_tv_settings_offer_fsr_and_recovery():
    app = read(ROOT / "psrelay" / "ui" / "web" / "app.js")
    for key in ("upscale", "upscale_to", "recovery"):
        assert re.search(r'\{ tv: true, key: "' + key + '"', app), key
    for key in ("fsr_sharpness", "fsr_denoise"):  # one row for both
        assert app.count('{ key: "' + key + '"') == 1, key
    assert '["fsr", "FSR 1.0"]' in app
    assert '!(row.tv && S.platform !== "androidtv")' in app
    pic = read(KT / "stream" / "PictureSettings.kt")
    from psrelay.core.config import StreamSettings
    fields = set(StreamSettings.__dataclass_fields__)
    for key in re.findall(r'st\.opt\w+\("(\w+)"', pic):
        assert key in fields, key
    assert "PictureSettings.fromStream(stream)" in read(KT / "home" / "PsrApi.kt")


def test_curl_reads_one_ca_bundle_with_mozilla_roots_and_chain_repair():
    # v1.66's CI run: certificates loaded, but Sony's still failed (curl 60).
    # curl now reads the bundle for every connection, the bundle has
    # Mozilla's roots too, and a missing intermediate is repaired.
    gradle = read(APP / "build.gradle")
    assert '"-DCURL_CA_BUNDLE=none"' in gradle
    ca = read(KT / "common" / "CaBundle.kt")
    assert "R.raw.psrelay_cacert" in ca
    pem = read(SRC / "res" / "raw" / "psrelay_cacert.pem")
    assert pem.count("BEGIN CERTIFICATE") > 100 and "# Label:" in pem
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    # The hosts libchiaki's PSN connection really uses.
    hp = read(ROOT / "build" / "chiaki-ng-src" / "lib" / "src" / "remote" / "holepunch.c") if (ROOT / "build" / "chiaki-ng-src").exists() else ""
    for host in ("web.np.playstation.com", "mobile-pushcl.np.communication.playstation.net", "asm.np.community.playstation.net"):
        assert f'"{host}",' in jni
        if hp:
            assert host in hp, host
    assert "chiaki_aia_recover(leaf, leaf_len" in jni and "CURLOPT_ERRORBUFFER" in jni


# ---- v1.68: Remote Play through PSN on Android (chiaki-ng PR #854) ----------
def test_android_psn_fixes_from_chiaki_ng_pr_854_are_patched_in():
    import importlib.util
    spec = importlib.util.spec_from_file_location("patch_libchiaki", ROOT / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert "patch_android_psn(Path(sys.argv[1]))" in read(ROOT / "scripts" / "patch_libchiaki.py")
    assert "#define HOLEPUNCH_USE_POLL" in m.ANDROID_POLL_DEF_NEW
    assert "getsockname(probe" in m.ANDROID_ADDR_NEW and "#ifdef __ANDROID__" in m.ANDROID_ADDR_NEW
    src = ROOT / "build" / "chiaki-ng-src" / "lib" / "src" / "remote" / "holepunch.c"
    if src.exists() and "HOLEPUNCH_USE_POLL" in read(src):
        hp = read(src)
        body = hp[hp.rindex("static ChiakiErrorCode check_candidates("):]
        body = body[:body.index("cleanup_sockets:")]
        assert "select(maxfd" not in body and "#elif defined(__ANDROID__)" not in body
        assert "poll(pollfds, npollfds, timeout_ms)" in body


def test_psn_failure_names_the_step_and_libchiakis_error():
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    t = jni[jni.index("static void *psrelay_psn_thread_func"):]
    for step in ("asking PSN for your PS5", "waiting for your PS5 to answer", "opening the connection (hole punch)"):
        assert step in t
    assert "psrelay_last_error(detail, sizeof(detail));" in t
    assert "level == CHIAKI_LOG_ERROR" in read(SRC / "cpp" / "log.c")


# ---- v1.69 ------------------------------------------------------------------
def test_android_drops_reconnect_through_the_reconnecting_screen():
    act = (KT / "stream/StreamActivity.kt").read_text(encoding="utf-8")
    api = (KT / "home/PsrApi.kt").read_text(encoding="utf-8")
    # No dialog over a black stream: back to the home screen, which reconnects.
    assert "reconnect(true, state.reasonString" in act and "R.string.action_reconnect" not in act
    assert "RESULT_RECONNECT" in act and "override fun finish()" in act and "EXTRA_UNREPAIRED, c[0]" in act
    assert 'watchdog("recovering"' in api and 'watchdog("streaming"' in api
    assert "max_recoveries" in api and "recovery_window_s" in api and "rules.next(" in api
    assert '"retry_now" -> { retryNow = true; true }' in api


def test_android_auto_bitrate_uses_native_counters_and_learns_per_route():
    api = (KT / "home/PsrApi.kt").read_text(encoding="utf-8")
    jni = (SRC / "cpp" / "chiaki-jni.c").read_text(encoding="utf-8")
    dec = (SRC / "cpp" / "video-decoder.c").read_text(encoding="utf-8")
    assert "JNI_FCN(sessionCounters)" in jni and "android_chiaki_video_decoder_counters" in dec
    assert "AutoBitrate.afterDrop" in api and "AutoBitrate.afterStream" in api and "AutoBitrate.startMbps" in api
    assert "profileFor(false)" in api and "profileFor(true)" in api


def test_android_logs_are_capped():
    log = (SRC / "cpp" / "log.c").read_text(encoding="utf-8")
    mgr = (KT / "common/LogManager.kt").read_text(encoding="utf-8")
    assert "LOG_MAX_BYTES (16L * 1024 * 1024)" in log and "more like:" in log and "LOG_BURST 5" in log
    assert "maxTotalBytes = 40L * 1024 * 1024" in mgr


def test_tv_keeps_standard_scaling_by_default_until_fsr_is_seen_on_a_shield():
    api = (KT / "home/PsrApi.kt").read_text(encoding="utf-8")
    assert 'it.optJSONObject("stream")?.put("upscale", "sharp")' in api


# ---- v1.78: curl's CA file is set at run time -------------------------------
def test_curl_ca_file_is_the_one_cabundle_wrote_not_a_built_in_path():
    # 7 Dec, v1.77 on the TV: every PSN connect failed at once with curl 77,
    # "Problem with the SSL CA cert (path? access rights?)". curl had a fixed
    # path, /data/data/io.psrelay.tv/files/cacert.pem, which is only the files
    # dir of Android's primary user.
    gradle = read(APP / "build.gradle")
    assert "/data/data/" not in gradle.split("CURL_CA_BUNDLE")[1].split("\n")[0]
    ca = read(KT / "common" / "CaBundle.kt")
    assert "/data/data/" not in ca.split("object CaBundle")[1]
    assert 'const val ENV = "PSRELAY_CA_FILE"' in ca and "File(context.filesDir, FILE)" in ca
    # Mozilla's list is written even if Android's own store can't be read.
    assert ca.index("Couldn't read Android's CA certificates") < ca.index("R.raw.psrelay_cacert")
    # Every curl handle libchiaki makes reads that file (aia.h, which
    # holepunch.c, aia.c and chiaki-jni.c include).
    import importlib.util
    spec = importlib.util.spec_from_file_location("patch_libchiaki", ROOT / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert 'getenv("PSRELAY_CA_FILE")' in m.CA_H_NEW and "CURLOPT_CAINFO, ca" in m.CA_H_NEW
    assert "#define curl_easy_init psrelay_curl_easy_init" in m.CA_H_NEW and "#ifdef __ANDROID__" in m.CA_H_NEW
    assert "patch_android_ca(Path(sys.argv[1]))" in read(ROOT / "scripts" / "patch_libchiaki.py")
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    assert jni.index("#include <curl/curl.h>") < jni.index('lib/src/aia.h"')
    # CI's emulator: the TLS check fails unless curl's CA file is that file,
    # and a certificate failure on screen names the file.
    i = jni.index("JNI_FCN(psrelayTlsCheck)")
    assert "probe != CURLE_SSL_CACERT_BADFILE" in jni[i:i + 4000]
    assert "#ifndef curl_easy_init\n#error" in jni
    # CURLINFO_CAINFO is curl's built-in default (none now), not a handle's file.
    assert "curl_easy_getinfo(failed, CURLINFO_CAINFO" not in jni and "&curl_ca" not in jni
    assert "psrelay_ca_status(status, sizeof(status));" in jni[jni.index("psrelay_last_error(detail"):]
    assert "CA certificates for PSN: .* in /data/" in read(ROOT / "scripts" / "android_smoketest.sh")


# ---- v1.79: the websocket's chain repair has a trust store ------------------
def test_chain_repair_reads_the_ca_file_curl_really_uses():
    # 7 Dec, v1.78 on the TV: "Push notification websocket failed to open".
    # Sony's websocket leaves out its intermediate; chiaki-ng's repair builds
    # its trust store from CURLINFO_CAINFO, which is none since v1.78.
    import importlib.util
    spec = importlib.util.spec_from_file_location("patch_libchiaki", ROOT / "scripts" / "patch_libchiaki.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert 'getenv("PSRELAY_CA_FILE")' in m.CAINFO_H_NEW and "#ifdef __ANDROID__" in m.CAINFO_H_NEW
    files = {f for f, _, _ in m.CAINFO_USES}
    assert files == {"aia_openssl.c", "remote/holepunch.c"}
    src = read(ROOT / "scripts" / "patch_libchiaki.py")
    assert "patch_cainfo(Path(sys.argv[1]))" in src
    assert src.index("patch_android_ca(Path(sys.argv[1]))") < src.index("patch_cainfo(Path(sys.argv[1]))")
    # The on-screen error says why the websocket didn't open.
    assert "failed to open: %s" in m.WS_ERR_MSG_NEW and "psrelay_ws_error" in m.WS_ERR_CURL_NEW
    # CI's emulator: the TLS check needs the repair's trust store.
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    i = jni.index("JNI_FCN(psrelayTlsCheck)")
    assert "chiaki_aia_trust_store(curl)" in jni[i:i + 6000] and "chain repair has no trust store" in jni[i:i + 6000]

# ---- v1.80: the Android audit (7 Dec) ----------------------------------------
def test_the_tv_tells_the_ps5_about_loss_as_windows_does():
    # packet_loss_max was left at 0, and libchiaki clamps the loss it reports
    # to it: the TV never reported any loss, so the PS5 never backed off.
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    engine = read(ENGINE)
    assert "connect_info.packet_loss_max = 0.05;" in jni
    assert "connect_info.enable_idr_on_fec_failure = false;" in jni
    assert "ci.packet_loss_max = cfg.recovery >= 2 ? 0.12 : 0.05;" in engine
    i = jni.index("JNI_FCN(sessionSetRecovery)")
    assert "stream_connection.packet_loss_max = level >= 2 ? 0.12 : 0.05;" in jni[i:i + 900]
    # Recovery (and with it the cap) is set before the stream connection starts.
    ss = read(KT / "session" / "StreamSession.kt")
    assert ss.index("session.setRecovery(recovery)") < ss.index("session.start()")


def test_a_frozen_picture_reconnects_on_the_tv_with_windows_limits():
    dec = read(SRC / "cpp" / "video-decoder.c")
    engine = read(ENGINE)
    for name in ("FREEZE_LIMIT_MS", "FREEZE_ARRIVING_LIMIT_MS"):
        win = re.search(r"#define " + name + r" (\d+)", engine).group(1)
        tv = re.search(r"#define PSRELAY_" + name + r" ([\d.]+)", dec).group(1)
        assert float(win) == float(tv), name
    assert re.search(r"p->shown_at,\s+PSRELAY_FREEZE_LIMIT_MS, PSRELAY_FREEZE_ARRIVING_LIMIT_MS, SILENCE_RIDE_OUT_MS", dec)
    assert "1e12" not in dec  # the limits that switched the reconnect off
    assert "pw == PW_RECONNECT && !p->reconnect_asked" in dec and "decoder->reconnect_cb(reason" in dec
    jni = read(SRC / "cpp" / "chiaki-jni.c")
    assert "session->video_decoder.reconnect_cb = psrelay_picture_reconnect;" in jni
    i = jni.index("static void psrelay_picture_reconnect(const char *reason, void *user)\n{")
    assert "session->stopping" in jni[i:i + 400] and "psrelay_quit(session, reason);" in jni[i:i + 400]
    # Stopping the session never looks like a freeze.
    f = jni.index("JNI_FCN(sessionFree)")
    assert jni.index("session->stopping = true;", f) < jni.index("android_chiaki_video_decoder_set_surface(", f)
    # An error quit after the picture played reconnects (StreamActivity).
    act = read(KT / "stream" / "StreamActivity.kt")
    assert "reconnect(true, state.reasonString" in act


def test_a_busy_decoder_does_not_drop_frames_silently():
    dec = read(SRC / "cpp" / "video-decoder.c")
    i = dec.index("static void *psrelay_input_thread_func(void *user)\n{")
    body = dec[i:i + 4000]
    assert "now_ms() - wait_from < DECODE_LATE_MS" in body
    assert "p->need_key = true;" in body and "p->local_dropped++;" in body
    assert "request_idr_limited(decoder);" in body


def test_a_first_connect_that_fails_is_retried_as_on_windows():
    api = read(KT / "home" / "PsrApi.kt")
    i = api.index("fun streamEnded(")
    end = api[i:]
    assert "sessActive = true\n\t\t\treturn reconnectOrEnd(end.reason, drop = true, played = false)" in end
    # The rules themselves: ReconnectRules.kt, checked by ReconnectRulesTest (JVM).
    rules = read(KT / "home" / "ReconnectRules.kt")
    assert "rules.next(now, drop, played, sessEverPlayed, sessAway, max, windowMs)" in api
    # Windows: through PSN at least 5, 4/8/12 s apart.
    assert "PSN_CONNECT_ATTEMPTS = 5" in rules and "PSN_SETTLE_MS = 4000L" in rules
    wd = read(ROOT / "psrelay" / "core" / "watchdog.py")
    assert "PSN_CONNECT_ATTEMPTS = 5" in wd and "cap = max(cap, self.PSN_CONNECT_ATTEMPTS)" in wd
    # Giving up before any picture shows the failure, not a stream summary.
    e = api.index("private fun endSession(")
    assert 'watchdog("failed", reason)' in api[e:e + 1500]
    assert "rules.reset()" in api[e:e + 1500]


def test_the_tv_updater_gets_past_blocked_github_servers():
    import ast
    route = read(KT / "update" / "GithubRoute.kt")
    up = read(ROOT / "psrelay" / "core" / "updater.py")
    win = ast.literal_eval(re.search(r"FALLBACK_IPS = (\{.*?\n\})", up, re.S).group(1))
    for host, ips in win.items():
        tv = re.search(r'"' + re.escape(host) + r'" to listOf\(([^)]*)\)', route).group(1)
        assert [s.strip().strip('"') for s in tv.split(",")] == list(ips), host
    # The real host name for SNI and the certificate check.
    assert "SNIHostName(host)" in route and 'endpointIdentificationAlgorithm = "HTTPS"' in route
    assert "getDefaultHostnameVerifier().verify(host, ssl.session)" in route
    uc = read(KT / "update" / "UpdateCheck.kt")
    assert "GithubRoute.get(URL(API), headers)" in uc
    assert uc.count("openDownload(update.url)") == 2


def test_small_android_fixes():
    vm = read(KT / "stream" / "StreamViewModel.kt")
    assert "_session" not in vm and "session.shutdown()" in vm
    ss = read(KT / "session" / "StreamSession.kt")
    assert "?: LongArray(6)" in ss


def test_picture_watch_with_the_tv_limits(tmp_path):
    import shutil
    import subprocess
    import pytest
    cc = shutil.which("gcc") or shutil.which("cc")
    if not cc:
        pytest.skip("no C compiler")
    main = r"""
#include <stdio.h>
#include <stdbool.h>
#include "hold-decide.h"
#define LIM 6000.0, 15000.0, SILENCE_RIDE_OUT_MS
static int fail(const char *w) { printf("WRONG: %s\n", w); return 1; }
int main(void)
{
  /* Frames keep arriving but nothing decodes or shows for 16 s: reconnect. */
  PictureWatch w = {0};
  int r = PW_NONE;
  double t;
  for(t = 10000; t < 26100 && r != PW_RECONNECT; t += 100)
    r = picture_watch(&w, t, 10000, t, t, 10000, LIM);
  if(r != PW_RECONNECT || t < 25000) return fail("frozen 15 s while frames arrive");
  /* 15 s of silence: kept; 21 s: reconnect. */
  PictureWatch s = {0};
  for(t = 10100; t < 25000; t += 100)
    if(picture_watch(&s, t, 10000, 10000, 10000, 10000, LIM) == PW_RECONNECT) return fail("15 s silence kept");
  if(picture_watch(&s, 31000, 10000, 10000, 10000, 10000, LIM) != PW_RECONNECT) return fail("21 s silence reconnects");
  /* Pictures showing: nothing. */
  PictureWatch k = {0};
  for(t = 10000; t < 60000; t += 100)
    if(picture_watch(&k, t, t, t, t, t, LIM) != PW_NONE) return fail("a playing stream is left alone");
  printf("ok\n");
  return 0;
}
"""
    (tmp_path / "t.c").write_text(main)
    exe = tmp_path / "t"
    subprocess.run([cc, "-std=c11", "-I", str(SRC / "cpp"), str(tmp_path / "t.c"), "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.stdout.strip() == "ok", out.stdout


def test_v184_config_migration_matches_windows():
    # config.py version 5: bitrate 30 -> 40, learned auto rates start over.
    api = read(SRC / "java/com/metallic/chiaki/home/PsrApi.kt")
    assert 'saved.optInt("config_version", 1)' in api and "if(version < 5)" in api
    assert 'st.put("bitrate_mbps", 40)' in api and 'put("auto_away_mbps", 0)' in api
    assert '"bitrate_mbps", 30)' not in api


def test_decode_flush_rule_is_the_windows_rule_shared():
    """v2.17 (ponytail audit 8): the decode-queue flush comes from the engine's
    own block in hold-decide.h, not constants copied by hand."""
    block = lambda s: re.search(r"// DECODE_FLUSH_BEGIN.*?// DECODE_FLUSH_END", s, re.S).group(0)
    assert block(read(SRC / "cpp" / "hold-decide.h")) == block(read(ENGINE))
    dec = read(SRC / "cpp" / "video-decoder.c")
    assert "if(decode_fell_behind(p->q_len," in dec
    assert "#define DECODE_BACKLOG" not in dec and "#define DECODE_LATE_MS" not in dec


def test_one_keyframe_slot_for_every_ask():
    """v2.17 (ponytail audit 2): every keyframe ask on the TV shares one 2.5 s
    slot, as on Windows; each caller used to keep its own timer."""
    dec = read(SRC / "cpp" / "video-decoder.c")
    asks = re.findall(r"request_idr_limited\(([^)]*)\)", dec)
    assert asks and all(a.strip() == "decoder" for a in asks[1:]), asks
    assert "last_flush_idr" not in dec and "last_input_idr" not in dec
    fn = dec[dec.index("static void request_idr_limited("):dec.index("bool android_chiaki_video_decoder_video_sample(")]
    assert "chiaki_mutex_lock(&p->mutex);" in fn and "p->last_idr_ms = t;" in fn


def test_fsr_copy_pass_takes_whole_source_rows():
    """v2.17 (ponytail audit 6): nearest filtering in the copy pass, so the
    picture isn't softened before FSR."""
    r = read(KT / "stream" / "FsrRenderer.kt")
    # v2.32: linear only once FSR is off and this pass does the enlarging.
    assert "oesFilter(if(plain && upscale) GLES20.GL_LINEAR else GLES20.GL_NEAREST)" in r


def test_fsr_steps_down_by_the_windows_rule():
    """v2.32: same limits as step_down in the engine (its behaviour is tested in SlowDrawsTest.kt).
    v2.55: the engine lightens the colour first, after 2 s; the TV draws its own way and has no such step."""
    rule = read(KT / "stream" / "SlowDraws.kt")
    assert "draw_ms > frame_ms * 0.8" in read(ENGINE) and "1000.0 / fps * 0.8" in rule
    assert "++*slow_draws > fps * (colour_full ? 2 : 3)" in read(ENGINE) and "slow > fps * 3" in rule
    assert "draw_ms * 0.9 + frame_gpu_ms * 0.1" in read(ENGINE) and "avgMs * 0.9 + drawMs * 0.1" in rule


def test_the_refresh_rate_is_held_between_tries_and_let_go_after():
    """v2.32: a reconnect mustn't blank a 50 Hz TV twice, and home gets the TV's own rate back."""
    home = read(KT / "home" / "HomeActivity.kt")
    assert "holdScreenMode(if(again || r.resultCode == StreamActivity.RESULT_FAILED) StreamActivity.screenModeId else 0)" in home
    api = read(KT / "home" / "PsrApi.kt")
    wd = api[api.index("private fun watchdog("):]
    assert 'if(state == "failed" || state == "stopped")\n\t\t\thome.holdScreenMode(0)' in wd[:wd.index("home.emit(")]


def test_fsr_copy_pass_debands_like_windows():
    """v2.31: dark gradients are debanded before FSR sharpens them, with
    Windows' radius and threshold, and dithered so they don't round back."""
    copy = re.search(r'FRAG_COPY = """(.*?)"""', read(KT / "stream" / "FsrRenderer.kt"), re.S).group(1)
    assert "16.0 * noise(" in copy and "step(vec3(0.003), abs(c - avg))" in copy
    assert "- 0.5) / 255.0" in copy
    assert 'glGetUniformLocation(copyProg, "pt"), 1f / videoW, 1f / videoH' in read(KT / "stream" / "FsrRenderer.kt")
    assert "deband = pl_deband_default_params;" in read(ENGINE)  # radius 16, threshold 3/1000


@pytest.mark.skipif(not shutil.which("glslangValidator"), reason="needs glslangValidator")
def test_fsr_copy_shader_compiles(tmp_path):
    """The TV compiles it when a stream starts; a mistake would only turn FSR off there."""
    for name in ("FRAG_COPY", "FRAG_PLAIN"):
        src = re.search(name + r' = """(.*?)"""', read(KT / "stream" / "FsrRenderer.kt"), re.S).group(1)
        f = tmp_path / (name + ".frag")
        f.write_text("#version 100\n" + src)
        r = subprocess.run(["glslangValidator", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout


def test_leaving_the_stream_keeps_it_for_a_minute():
    """v2.28: Home (PS on a SHIELD) ended the session, and coming back took a new
    PSN connection. It now stays 60 s, silent and with nothing pressed."""
    act = read(KT / "stream" / "StreamActivity.kt")
    assert "AWAY_GRACE_MS = 60_000L" in act
    pause = act[act.index("override fun onPause()"):]
    pause = pause[:pause.index("\n\t}\n")]
    # A stream that ends still closes at once: the next one starts right after.
    assert pause.index("isFinishing") < pause.index("session.shutdown()") < pause.index("session.leave()")
    assert "postDelayed(endAway, AWAY_GRACE_MS)" in pause
    # The timer doesn't run while the TV sleeps; coming back checks the real time.
    resume = act[act.index("override fun onResume()"):]
    resume = resume[:resume.index("\n\t}\n")]
    late = resume[resume.index("awayMs >= AWAY_GRACE_MS"):resume.index("leftAt = 0L\n\t\tval kept")]
    assert "endAwayStream()" in late and "return" in late
    # Connected while away already started the 5 s check: never two of them.
    assert resume.index("removeCallbacks(recoveryTick)") < resume.index("postDelayed(recoveryTick")
    # Both ways past the minute close this screen and connect again; closing only
    # the session made the late "Stopped" event end the next one.
    timer = act[act.index("private val endAway = Runnable"):]
    assert timer.index("endAwayStream()") < timer.index("session.shutdown()")
    end = act[act.index("private fun endAwayStream()"):]
    assert "reconnect(false" in end[:end.index("\n\t}\n")]
    assert "if(leftAt != 0L) maxOf(leftAt, playStart)" in act  # time away isn't time played
    session = read(KT / "session" / "StreamSession.kt")
    leave = session[session.index("fun leave()"):session.index("fun resume()")]
    assert "input.releaseAll()" in leave and "setAudioOn(false)" in leave


def test_coming_back_is_not_taken_for_a_frozen_picture():
    """v2.28: nothing is shown while away, so picture_watch's freeze clock must
    start again before the new decoder's output thread runs, or it reconnects."""
    dec = read(SRC / "cpp" / "video-decoder.c")
    body = dec[dec.index("void android_chiaki_video_decoder_set_surface("):]
    assert body.index("p->shown_at = now_ms();") < body.index("chiaki_thread_create(&decoder->output_thread")
