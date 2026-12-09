package com.contentstudio.app.runtime

import java.util.concurrent.atomic.AtomicBoolean
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RuntimeSetupGateTest {
    @Test
    fun failedBridgeShutdownPreventsAnyRuntimeMutation() {
        val prepared = AtomicBoolean(false)
        val shutdownAttempted = AtomicBoolean(false)

        val result = RuntimeSetupGate.runAfterConfirmedShutdown(
            shutdownBridge = {
                shutdownAttempted.set(true)
                false
            },
            prepareRuntime = { prepared.set(true) },
        )

        assertFalse(result)
        assertTrue(shutdownAttempted.get())
        assertFalse("Runtime files must not be mutated while the old Bridge may still run", prepared.get())
    }

    @Test
    fun runtimeMutationBeginsOnlyAfterBridgeShutdownIsConfirmed() {
        val shutdownComplete = AtomicBoolean(false)
        val preparedAfterShutdown = AtomicBoolean(false)

        val result = RuntimeSetupGate.runAfterConfirmedShutdown(
            shutdownBridge = {
                shutdownComplete.set(true)
                true
            },
            prepareRuntime = {
                preparedAfterShutdown.set(shutdownComplete.get())
            },
        )

        assertTrue(result)
        assertTrue(preparedAfterShutdown.get())
    }
    @Test
    fun runtimeEnsureIsBlockedWhileSetupMutatesFiles() {
        assertFalse(RuntimeSetupGate.shouldAllowBridgeEnsure(setupInProgress = true))
        assertTrue(RuntimeSetupGate.shouldAllowBridgeEnsure(setupInProgress = false))
    }

}
