#!/usr/bin/env bash
# PSRelay for Android TV: the APK.
#
# libchiaki is the same as the Windows engine's: chiaki-ng at CHIAKI_REF with
# PSRelay's fixes (scripts/patch_libchiaki.py). The Android app is PSRelay's
# copy of chiaki-ng's android/ project (./android), dropped into that source
# tree, where its CMake build finds libchiaki.
#
# Needs: JDK 17+, ANDROID_HOME (or ANDROID_SDK_ROOT) with platform 35,
# build-tools 35, NDK 28.2.13676358 and CMake 3.22.1.
# Signing: ANDROID_KEYSTORE (path), ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS
# and ANDROID_KEY_PASSWORD sign a release build; without them the APK is a
# debug build (installs fine, but a later signed release can't update it).
#
#     bash scripts/build_android.sh
set -euo pipefail
cd "$(dirname "$0")/.."

CHIAKI_REF="${CHIAKI_REF:-v1.10.1}"   # the same libchiaki version as the Windows engine
SRC=build/chiaki-ng-android-src
VERSION=$(python3 -c "import psrelay; print(psrelay.__version__)")

if [ ! -d "$SRC" ]; then
	git clone --depth 1 --branch "$CHIAKI_REF" --recurse-submodules --shallow-submodules \
		https://github.com/streetpea/chiaki-ng.git "$SRC"
fi
python3 scripts/patch_libchiaki.py "$SRC"

# PSRelay's Android app in place of chiaki-ng's (its CMake path is ../../CMakeLists.txt).
rm -rf "$SRC/android"
cp -r android "$SRC/android"
# v1.65: the home screen is the Windows app's own page, with the Windows
# app's default settings (psrelay/core/config.py) for PsrApi to start from.
WEB="$SRC/android/app/src/main/assets/web"
mkdir -p "$WEB"
cp -r psrelay/ui/web/. "$WEB/"
python3 -c 'import json; from dataclasses import asdict; from psrelay.core.config import AppConfig; print(json.dumps(asdict(AppConfig())))' > "$WEB/default-config.json"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
echo "sdk.dir=$SDK" > "$SRC/android/local.properties"

if [ -n "${ANDROID_KEYSTORE:-}" ]; then
	{
		echo "chiakiKeystore=$(realpath "$ANDROID_KEYSTORE")"
		echo "chiakiKeystorePW=$ANDROID_KEYSTORE_PASSWORD"
		echo "chiakiKeyAlias=$ANDROID_KEY_ALIAS"
		echo "chiakiKeyPW=$ANDROID_KEY_PASSWORD"
	} >> "$SRC/android/local.properties"
	TASK=assembleRelease; KIND=release
else
	TASK=assembleDebug; KIND=debug
fi

(cd "$SRC/android" && chmod +x gradlew && ./gradlew --no-daemon -PpsrelayVersion="$VERSION" testDebugUnitTest "$TASK")
# What StreamLookTest drew: the stream menu and notices at a TV's size.
rm -rf android-look && cp -r "$SRC/android/app/build/look" android-look

mkdir -p dist
APK=$(ls "$SRC"/android/app/build/outputs/apk/$KIND/*.apk | head -1)
OUT="dist/PSRelay-v$VERSION-androidtv.apk"
[ "$KIND" = debug ] && OUT="dist/PSRelay-v$VERSION-androidtv-debug.apk"
cp "$APK" "$OUT"
cp "$SRC/COPYING" dist/LICENSE-libchiaki.txt
echo "Built $OUT ($KIND) on libchiaki from chiaki-ng $CHIAKI_REF (AGPL-3.0)"
