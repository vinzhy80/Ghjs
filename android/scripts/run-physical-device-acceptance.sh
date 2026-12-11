#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ANDROID_DIR="$ROOT_DIR/android"
ARTIFACT_DIR="${ARTIFACT_DIR:-$ROOT_DIR/artifacts/android-physical-usb}"
ADB_BIN="${ADB:-adb}"

fail() {
  echo "ERROR: $*" >&2
  exit 2
}

command -v "$ADB_BIN" >/dev/null 2>&1 || fail "adb tidak ditemukan. Pasang Android SDK Platform Tools dan pastikan adb ada di PATH."

CONNECTED_DEVICES=()
while IFS= read -r connected_serial; do
  [ -n "$connected_serial" ] && CONNECTED_DEVICES+=("$connected_serial")
done < <("$ADB_BIN" devices | awk 'NR > 1 && $2 == "device" { print $1 }')
if [ "${#CONNECTED_DEVICES[@]}" -ne 1 ]; then
  printf 'Perangkat ADB aktif yang terdeteksi: %s\n' "${#CONNECTED_DEVICES[@]}" >&2
  "$ADB_BIN" devices -l >&2 || true
  fail "Hubungkan tepat satu perangkat Android fisik yang telah mengizinkan USB debugging. Lepas emulator/perangkat lain."
fi

SERIAL="${CONNECTED_DEVICES[0]}"
adb_shell() {
  "$ADB_BIN" -s "$SERIAL" shell "$@"
}

DEVICE_ABIS="$(adb_shell getprop ro.product.cpu.abilist | tr -d '\r')"
case ",$DEVICE_ABIS," in
  *,arm64-v8a,*) ;;
  *) fail "Perangkat bukan ARM64 (ro.product.cpu.abilist=$DEVICE_ABIS)." ;;
esac

QEMU="$(adb_shell getprop ro.kernel.qemu | tr -d '\r')"
BOOT_QEMU="$(adb_shell getprop ro.boot.qemu | tr -d '\r')"
if [ "$QEMU" = "1" ] || [ "$BOOT_QEMU" = "1" ]; then
  fail "Target terdeteksi sebagai emulator, bukan perangkat fisik."
fi

SDK_LEVEL="$(adb_shell getprop ro.build.version.sdk | tr -d '\r')"
case "$SDK_LEVEL" in
  ''|*[!0-9]*) fail "Android API level perangkat tidak dapat dibaca (nilai=$SDK_LEVEL)." ;;
esac
if [ "$SDK_LEVEL" -lt 29 ]; then
  fail "Acceptance suite memerlukan Android 10 / API 29 atau lebih baru untuk pemeriksaan MediaStore."
fi

mkdir -p "$ARTIFACT_DIR"
cat > "$ARTIFACT_DIR/device-summary.txt" <<EOF
serial=$SERIAL
abi=$DEVICE_ABIS
api_level=$SDK_LEVEL
manufacturer=$(adb_shell getprop ro.product.manufacturer | tr -d '\r')
model=$(adb_shell getprop ro.product.model | tr -d '\r')
hardware=$(adb_shell getprop ro.hardware | tr -d '\r')
emulator_property=$QEMU
EOF

capture_evidence() {
  local exit_code=$?
  trap - EXIT
  set +e
  "$ADB_BIN" -s "$SERIAL" logcat -d -v threadtime > "$ARTIFACT_DIR/device-logcat.txt" 2>&1
  for source in \
    "$ANDROID_DIR/app/build/outputs/androidTest-results/connected/debug" \
    "$ANDROID_DIR/app/build/reports/androidTests/connected/debug"; do
    if [ -d "$source" ]; then
      target="$ARTIFACT_DIR/$(basename "$(dirname "$source")")-$(basename "$source")"
      mkdir -p "$target"
      cp -R "$source"/. "$target"/
    fi
  done
  printf 'exit_code=%s\n' "$exit_code" > "$ARTIFACT_DIR/runner-exit.txt"
  echo "Bukti perangkat tersimpan di: $ARTIFACT_DIR" >&2
  exit "$exit_code"
}
trap capture_evidence EXIT

"$ADB_BIN" -s "$SERIAL" logcat -c
echo "Target fisik terverifikasi: serial=$SERIAL, ABI=$DEVICE_ABIS, API=$SDK_LEVEL"
echo "Mengambil bootstrap Termux ARM64 dan menjalankan instrumentation pada perangkat yang sama."

bash "$ROOT_DIR/android/scripts/download-bootstrap.sh" aarch64
(
  cd "$ANDROID_DIR"
  chmod +x ./gradlew
  ./gradlew --no-daemon --stacktrace \
    -Pandroid.testInstrumentationRunnerArguments.EXPECTED_TERMUX_ARCH=aarch64 \
    :app:connectedDebugAndroidTest
) 2>&1 | tee "$ARTIFACT_DIR/gradle-connected-android-test.log"
