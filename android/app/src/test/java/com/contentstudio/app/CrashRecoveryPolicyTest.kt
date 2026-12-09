package com.contentstudio.app

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CrashRecoveryPolicyTest {
    @Test
    fun mainApplicationProcessOwnsCrashRecoveryHandler() {
        assertTrue(
            CrashRecoveryPolicy.isMainProcess(
                packageName = "com.contentstudio.app",
                processName = "com.contentstudio.app",
            )
        )
    }

    @Test
    fun isolatedCrashProcessDoesNotInstallRecursiveRecoveryHandler() {
        assertFalse(
            CrashRecoveryPolicy.isMainProcess(
                packageName = "com.contentstudio.app",
                processName = "com.contentstudio.app:crash",
            )
        )
    }

    @Test
    fun unknownOrUnrelatedProcessDoesNotInstallMainRuntimeHandler() {
        assertFalse(CrashRecoveryPolicy.isMainProcess("com.contentstudio.app", null))
        assertFalse(
            CrashRecoveryPolicy.isMainProcess(
                "com.contentstudio.app",
                "com.contentstudio.app:worker",
            )
        )
    }
}
