#!/bin/sh
# Installs the app on the emulator, runs the device test and takes screenshots.
set -eu
APP=com.zeph.goaltracker
SHOTS=screenshots
mkdir -p "$SHOTS"
# Slow emulators freeze their own system apps, and those pop-ups would cover the app.
adb shell settings put global hide_error_dialogs 1
adb logcat -c || true
adb install -r app/build/outputs/apk/release/app-release.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk || true

# The test runs against the debug build, signed with the same key, then the release build goes over it.
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am instrument -w "$APP.test/androidx.test.runner.AndroidJUnitRunner" | tee instrument.txt
adb exec-out screencap -p > "$SHOTS/after-test.png"
adb logcat -d -s AndroidRuntime:E chromium:I TestRunner:I > "$SHOTS/log.txt" || true
grep -q "^OK (" instrument.txt

adb install -r app/build/outputs/apk/release/app-release.apk
adb shell am start -W -n "$APP/.MainActivity"
sleep 25
adb exec-out screencap -p > "$SHOTS/light.png"
adb shell cmd uimode night yes
sleep 25
adb exec-out screencap -p > "$SHOTS/dark.png"
adb shell pidof "$APP"
