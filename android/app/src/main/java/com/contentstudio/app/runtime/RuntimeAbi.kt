package com.contentstudio.app.runtime

/**
 * Returns true only when ARM64 is the device's primary runtime ABI.
 *
 * SUPPORTED_ABIS is ordered by preference. Secondary translation ABIs must not
 * be treated as the ABI of the running application process (notably on x86_64 emulators).
 */
internal fun isNativeArm64Runtime(supportedAbis: Array<String>): Boolean =
    supportedAbis.firstOrNull() == "arm64-v8a"
