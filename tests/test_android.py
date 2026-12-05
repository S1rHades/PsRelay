"""v1.63: PSRelay for Android TV (android/). The APK is built and start-up
tested in CI (.github/workflows/android.yml); these check that the pieces
stay wired together."""

import re
from pathlib import Path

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


def test_in_stream_menu_hold_options_and_two_press_end():
    menu = read(KT / "stream" / "StreamMenu.kt")
    assert "const val HOLD_MS = 600L" in menu
    assert "SONY_VENDOR_ID = 0x054C" in menu
    assert "if(endArmed) Choice.END_STREAM" in menu
    act = read(KT / "stream" / "StreamActivity.kt")
    assert "KeyEvent.KEYCODE_BUTTON_START" in act and "postDelayed(openMenuRunnable, StreamMenu.HOLD_MS)" in act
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
    windows_only = {"set_fullscreen", "run_hw_check", "diagnostics_save", "set_token_from_clipboard", "clear_token",
                    "start_remap", "reset_mapping"}
    missing = called - flat - windows_only
    assert not missing, missing
    # Windows-only calls are behind PC-only rows (pc: true), hidden on TV.
    for row in ("diagnostics", "update_access", "mapping", "fullscreen"):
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
    order = ["chiaki_holepunch_upnp_discover", "chiaki_holepunch_session_create(", "holepunch_session_create_offer",
             "chiaki_holepunch_session_start(", "chiaki_holepunch_session_punch_hole(", "chiaki_session_start("]
    for src in (jni[jni.index("psrelay_psn_thread_func"):], engine[engine.index("static DWORD WINAPI session_thread"):]):
        pos = [src.index(f) for f in order]
        assert pos == sorted(pos)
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
