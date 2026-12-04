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
adb shell am start -W -n "$PKG/com.metallic.chiaki.main.MainActivity"
sleep 15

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
# PSRelay's libchiaki fixes are compiled in (a log line patch_libchiaki.py adds).
# (Through a file: grep -q quitting early would break the pipe under pipefail.)
unzip -p "$APK" lib/x86_64/libchiaki-jni.so > libchiaki-jni.so
strings libchiaki-jni.so > libchiaki-strings.txt
grep -c "PSRelay: launch spec" libchiaki-strings.txt > /dev/null || { echo "libchiaki-jni.so lacks PSRelay's patches"; exit 1; }
echo "PSRelay started (pid $PID) with libchiaki-jni.so loaded"
