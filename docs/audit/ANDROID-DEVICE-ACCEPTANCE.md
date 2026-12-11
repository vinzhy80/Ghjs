# Android Device Acceptance — Remote Physical Device QA

## Decision

Use **Firebase Test Lab** as the first remote physical-device execution lane. This removes the dependency on a phone being physically attached to a developer workstation or to this coding session. GitHub Actions builds a debug-only test target, submits the app and instrumentation APK to a real Android device, and returns test results, logcat and video artifacts.

This is not a release build pipeline. APKs are generated only as inputs to the device test.

## No-cost limits and lifecycle

On the Firebase Spark (no-cost) plan, the documented Test Lab quota is up to **5 physical-device test runs per day** and **10 virtual-device test runs per day** per Firebase project. Spark does not require a payment method. Quotas are shared at project level across Test Lab APIs and matrices.

Firebase Test Lab is scheduled to shut down on **30 September 2027**. Google identifies Developer Device Platform as its successor, but it is currently in Preview and requires Cloud Billing. Therefore, Test Lab is the practical no-cost route for current QA, while this workflow must be migrated before the shutdown date. Do not enable paid billing or incur over-quota charges without explicit approval.

References:
- https://firebase.google.com/docs/test-lab/usage-quotas-pricing
- https://firebase.google.com/docs/test-lab/android/command-line
- https://firebase.google.com/docs/test-lab/migrate

## One-time repository configuration

1. Create a **dedicated Firebase QA project**. The app is submitted directly as an APK; Firebase SDK integration inside ContentStudio is not required for this test lane. Do not reuse a production Firebase/Google Cloud project.
2. Keep the QA project on the Firebase Spark plan for the no-cost Test Lab quota; do not attach a billing account.
3. Enable the **Testing API** for the linked Google Cloud project.
4. Create a service account only for this repository's CI. For the default Firebase-created Test Lab results bucket used by the gcloud CLI, Google's IAM guide requires the principal running tests to have `roles/editor` on the Firebase project. This is broad access, so isolate it to the dedicated QA project, which must contain no production data. Do not grant it Editor on a production project and do not use a personal Google account.
5. Add the service-account JSON as the GitHub repository secret:
   - `FIREBASE_SERVICE_ACCOUNT_JSON`
6. Add the Firebase project ID as a GitHub repository variable:
   - `FIREBASE_PROJECT_ID`
7. Run the GitHub Actions workflow **Android Physical Device Acceptance** manually. Default target is Pixel 8a (`akita`) on Android 15 (API `35`). This device/version pair is listed in the current Firebase Test Lab device catalog; before dispatch, still confirm current capacity and availability using `gcloud firebase test android models describe akita` and `gcloud firebase test android models list`.

The service-account key is only consumed by the manually dispatched workflow. Never put the JSON key in the repository, source code, workflow YAML, logs, or issue comments. The gcloud default-results-bucket permission requirement is documented by Google here: https://firebase.google.com/docs/test-lab/android/iam-permissions-reference.

## What the instrumented suite verifies

The tests are executed with Android Test Orchestrator. Each test method runs in a fresh app process while app data is retained:

1. Start the actual app and wait for its Linux runtime and authenticated local Bridge to become ready.
2. Verify the Termux bootstrap is installed.
3. Execute FFmpeg on the Android device to generate a small MP4 file.
4. Execute FFprobe against that MP4 and require a successful video-stream inspection.
5. Query the actual Bridge Gallery tree and require the rendered MP4 to be published as a finished asset.
6. Let Orchestrator restart the app process between test methods.
7. Verify the output file and Gallery listing are still present after restart, and assert that the process ID changed.

A passing run therefore provides evidence from the selected physical Android device, not just Kotlin compilation or a desktop unit test. It is still a bounded smoke/acceptance suite; it does not replace testing the complete user-driven production UI flow, provider/network failures, multiple device vendors, or long renders.

## No-cost physical-device fallback (without Firebase)

When Firebase Test Lab reports `TEST_QUOTA_EXCEEDED`, cannot allocate the selected model, or its credentials are unavailable, use the real phone attached to a workstation instead of retrying Test Lab repeatedly.

Requirements: Android SDK Platform Tools (`adb`), Java 17, Android SDK/build tools, Bash, and exactly one authorized physical ARM64 device connected over USB. The device must be Android 10 / API 29 or newer because the suite verifies MediaStore. USB debugging must already be authorized on the device.

From the repository root:

```bash
bash android/scripts/run-physical-device-acceptance.sh
```

First-time preparation for a cookie-backed YouTube test (same workstation and same debug signing identity):

```bash
bash android/scripts/download-bootstrap.sh aarch64
cd android
./gradlew --no-daemon :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Open Content Studio on that phone, complete first-run bootstrap, then import your own Netscape cookies file at Settings → “Akses YouTube (opsional)” → “IMPOR COOKIES.TXT”. Return to the repository root and run the USB acceptance command above. The Android test configuration sets `clearPackageData=false`, so AndroidX Test Orchestrator does not intentionally wipe the app's private cookie store during this run. `adb install -r` must use the same debug signing identity as the test build; do not uninstall an existing app merely to force installation, because uninstalling deletes the private cookie jar and app data. If the installed app is a differently signed release variant, use a separate test device or explicitly back up what matters, reinstall the debug QA variant, and re-import the cookie file.


The script verifies the device ABI and rejects emulators, downloads/verifies the Termux `aarch64` bootstrap, then runs Gradle's `:app:connectedDebugAndroidTest` on that attached device with `EXPECTED_TERMUX_ARCH=aarch64`. JUnit reports and device logcat are saved under `artifacts/android-physical-usb/`. It does not need Firebase credentials, a paid device farm, or OpenRouter credentials. It builds only debug/instrumentation targets required for the test; it does not build or sign a release APK.

The live OpenRouter test is intentionally skipped in this local lane when no verified API key/model arguments are supplied. That skip is not a provider PASS: real provider Chat UI acceptance remains a separate open gate. The local lane still executes the physical runtime, yt-dlp/media acquisition, FFmpeg/FFprobe, TTS, Gallery and restart tests.

For a real YouTube acquisition attempt, first open the installed Content Studio app and go to Settings → “Akses YouTube (opsional)” → “IMPOR COOKIES.TXT”. Select a Netscape-format cookies.txt exported from your own browser session. The app validates it and stores it in private app storage with mode 0600; it is not committed, logged, or sent to another service. Keep the same app data when running the USB instrumentation command so the imported cookie jar remains available. Never paste cookie contents into a GitHub issue, commit, test log, or chat. If the test receives a YouTube bot/sign-in challenge, treat acquisition as failed; a pass requires a verified video ID, download of that same video, successful FFprobe QA, and project/library/Gallery verification.

The runner requires a phone to be physically attached to the computer executing it; it cannot run on a hosted GitHub Actions runner without a self-hosted machine and attached device.

## Honest acceptance gates

- CI build success is not physical-device acceptance.
- A Firebase test matrix must finish with all instrumented tests passed.
- Retain the Firebase matrix link and its video/log artifacts as evidence.
- FFmpeg, FFprobe, Gallery, and process-restart gates remain **BLOCKED** until a physical-device matrix actually passes.
- No release APK build, release signing, or distribution is part of this workflow.

## Known platform sunset

Google announced that Firebase Test Lab will be fully shut down on 30 September 2027. The successor, Developer Device Platform, is currently Preview and requires Cloud Billing. Reassess the migration before the sunset; do not silently switch this project to a paid service.
