#!/usr/bin/env bash
# PSRelay for Android TV: does the APK install, start, and load PSRelay's
# libchiaki? Run on an emulator in CI (.github/workflows/android.yml): no PS5
# there, so this checks the app, not streaming.
#
#     bash scripts/android_smoketest.sh dist/PSRelay-vX.Y-androidtv.apk
set -euo pipefail
APK="$1"
PKG=io.psrelay.tv

adb wait-for-device
adb install -r "$APK"
adb logcat -c
# The launcher's entry: the home screen (the Windows app's page, v1.65).
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 > /dev/null
sleep 20

PID=$(adb shell pidof "$PKG" | tr -d '\r' || true)
adb logcat -d > logcat.txt || true
if [ -z "$PID" ] || grep -E "FATAL EXCEPTION|UnsatisfiedLinkError" logcat.txt | grep -q .; then
	echo "PSRelay crashed or isn't running:"
	grep -E -A20 "FATAL EXCEPTION|UnsatisfiedLinkError" logcat.txt | head -60 || true
	exit 1
fi
# The home screen looks for consoles at once, through libchiaki: the app logs
# once the library is loaded and a call into it has answered.
if ! grep -q "libchiaki-jni loaded: " logcat.txt; then
	echo "PSRelay is running but libchiaki-jni.so didn't load. PSRelay's log lines:"
	grep -E "PSRelay|chiaki|Discovery" logcat.txt | tail -30 || true
	exit 1
fi
grep "libchiaki-jni loaded: " logcat.txt | tail -1
# The home screen: the page loaded, its script ran and asked PsrApi for the
# state (bridge.js -> window.PSRelayNative), with no script errors.
if ! grep -q "PSRelay home: get_state answered" logcat.txt; then
	echo "The home screen didn't start. Its log lines:"
	grep -E "PSRelay|chromium|page:" logcat.txt | tail -40 || true
	exit 1
fi
if grep -E "page: .*Uncaught" logcat.txt > page-errors.txt; then
	echo "The home screen's script failed:"; cat page-errors.txt; exit 1
fi
# v1.66: libcurl (PSN's HTTPS) reaches Sony with Android's CA certificates.
# In v1.65 it had none and every PSN connection failed at once.
if ! grep -q "PSRelay TLS check: ok" logcat.txt; then
	echo "libcurl couldn't reach Sony over HTTPS:"; grep -E "PSRelay TLS check|CA certificates" logcat.txt || true; exit 1
fi
grep "PSRelay TLS check" logcat.txt | tail -1
# v1.78: curl reads the CA file CaBundle wrote, at its real path (the TLS
# check above is only "ok" if curl's CA file is that file); no fixed path.
if ! grep -q "CA certificates for PSN: .* in /data/" logcat.txt; then
	echo "CaBundle didn't write the CA certificates:"; grep -E "CA certificates" logcat.txt || true; exit 1
fi
# The controller moves focus (D-pad right, then back), then a screenshot for the release check.
adb shell input keyevent KEYCODE_DPAD_RIGHT
sleep 1
adb shell input keyevent KEYCODE_DPAD_LEFT
sleep 2
adb exec-out screencap -p > android-home.png || true
adb logcat -d > logcat.txt || true
if grep -E "FATAL EXCEPTION" logcat.txt | grep -q .; then
	echo "PSRelay crashed after a key press:"; grep -E -A20 "FATAL EXCEPTION" logcat.txt | head -40; exit 1
fi
# v2.28: Home, then the TV launcher's own intent (LAUNCHER above): PSRelay comes
# back as it was, not as a second home screen on top (of a running stream).
adb shell input keyevent KEYCODE_HOME
sleep 2
adb shell am start -a android.intent.action.MAIN -c android.intent.category.LEANBACK_LAUNCHER -f 0x10200000 -n "$PKG/com.metallic.chiaki.home.HomeActivity" > /dev/null
sleep 4
adb logcat -d > logcat.txt || true
if grep -E "FATAL EXCEPTION" logcat.txt | grep -q . || [ "$(adb shell pidof "$PKG" | tr -d '\r')" != "$PID" ]; then
	echo "PSRelay crashed coming back from Home:"; grep -E -A20 "FATAL EXCEPTION" logcat.txt | head -40; exit 1
fi
if ! grep -q "PSRelay is already open: going back to it" logcat.txt; then
	echo "Coming back from Home opened a second home screen:"; adb shell dumpsys activity activities | grep -E "Hist|HomeActivity" | head -20; exit 1
fi
# v2.32: PSRelay killed by a crash in native code during a stream (its mark
# file is there) says so at the next start.
adb root > /dev/null && sleep 3 && adb wait-for-device
F=/data/data/$PKG/files
adb shell "date +%s000 > $F/stream-mark && chown \$(stat -c %u:%g $F) $F/stream-mark && restorecon $F/stream-mark"
sleep 1
adb shell kill -SEGV "$PID"
sleep 5
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 > /dev/null
sleep 10
adb logcat -d > logcat.txt || true
if ! grep "PSRelay died during its last stream: native crash" logcat.txt; then
	echo "A crash during a stream went unnoticed:"; grep -E "DEBUG|PSRelay" logcat.txt | tail -40 || true; exit 1
fi
if adb shell "[ -e $F/stream-mark ]"; then echo "The crash would be reported again at every start"; exit 1; fi
# PSRelay's libchiaki fixes are compiled in (a log line patch_libchiaki.py adds).
# (Through a file: grep -q quitting early would break the pipe under pipefail.)
unzip -p "$APK" lib/x86_64/libchiaki-jni.so > libchiaki-jni.so
strings libchiaki-jni.so > libchiaki-strings.txt
grep -c "PSRelay: launch spec" libchiaki-strings.txt > /dev/null || { echo "libchiaki-jni.so lacks PSRelay's patches"; exit 1; }
echo "PSRelay started (pid $PID) with libchiaki-jni.so loaded"
