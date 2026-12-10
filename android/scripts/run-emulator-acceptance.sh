#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ARTIFACT_DIR="$ROOT_DIR/artifacts"
mkdir -p "$ARTIFACT_DIR"

capture_logcat() {
  adb logcat -d > "$ARTIFACT_DIR/android-emulator-logcat.txt" 2>&1 || true
}
trap capture_logcat EXIT

adb wait-for-device
DEVICE_ABI="$(adb shell getprop ro.product.cpu.abi | tr -d '\r')"
DEVICE_SDK="$(adb shell getprop ro.build.version.sdk | tr -d '\r')"
printf '%s\n' "$DEVICE_ABI" > "$ARTIFACT_DIR/device-abi.txt"
printf '%s\n' "$DEVICE_SDK" > "$ARTIFACT_DIR/device-sdk.txt"

[[ "$DEVICE_ABI" == "x86_64" ]]
[[ "$DEVICE_SDK" =~ ^[0-9]+$ ]]
(( DEVICE_SDK >= 35 ))

cd "$ROOT_DIR/android"
./gradlew --no-daemon --stacktrace \
  -PcontentStudioEnableX86_64EmulatorAbi=true \
  -Pandroid.testInstrumentationRunnerArguments.EXPECTED_TERMUX_ARCH=x86_64 \
  -Pandroid.testInstrumentationRunnerArguments.notClass=com.contentstudio.app.runtime.OpenRouterFreeChatUiAcceptanceTest \
  :app:connectedDebugAndroidTest

if [[ "${RUN_LIVE_PROVIDER:-false}" == "true" ]]; then
  : "${OPENROUTER_API_KEY:?OPENROUTER_API_KEY is required for opted-in live provider testing}"
  : "${OPENROUTER_FREE_MODEL:?OPENROUTER_FREE_MODEL is required for opted-in live provider testing}"
  ./gradlew --no-daemon --stacktrace \
    -PcontentStudioEnableX86_64EmulatorAbi=true \
    -Pandroid.testInstrumentationRunnerArguments.EXPECTED_TERMUX_ARCH=x86_64 \
    -Pandroid.testInstrumentationRunnerArguments.class=com.contentstudio.app.runtime.OpenRouterFreeChatUiAcceptanceTest \
    -Pandroid.testInstrumentationRunnerArguments.OPENROUTER_API_KEY="$OPENROUTER_API_KEY" \
    -Pandroid.testInstrumentationRunnerArguments.OPENROUTER_FREE_MODEL="$OPENROUTER_FREE_MODEL" \
    :app:connectedDebugAndroidTest
fi
