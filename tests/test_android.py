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
