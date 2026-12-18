#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "[1/4] Checking PICO headset connection..."
pico-cli device list

echo "[2/4] Building debug APK..."
./gradlew :app:assembleDebug

echo "[3/4] Installing APK to PICO headset..."
pico-cli app install app/build/outputs/apk/debug/app-debug.apk

echo "[4/4] Launching GothicStation..."
pico-cli app launch com.stationescape.gothic

echo "Done! Tailing GothicStation logs for 8s..."
adb logcat -d -s GothicStation GothicAudio AndroidRuntime | tail -n 30 || true
