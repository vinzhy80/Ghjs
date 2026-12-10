package com.contentstudio.app.runtime

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RuntimeAbiTest {
    @Test
    fun x86EmulatorDoesNotEnableArm64CliWhenArm64IsOnlyASecondaryTranslationAbi() {
        assertFalse(isNativeArm64Runtime(arrayOf("x86_64", "arm64-v8a", "armeabi-v7a")))
        assertFalse(isNativeArm64Runtime(arrayOf("x86", "armeabi-v7a")))
    }

    @Test
    fun nativeArm64DeviceEnablesArm64OptionalHelper() {
        assertTrue(isNativeArm64Runtime(arrayOf("arm64-v8a", "armeabi-v7a")))
    }

    @Test
    fun missingAbiDoesNotEnableArm64Helper() {
        assertFalse(isNativeArm64Runtime(emptyArray()))
    }
}
