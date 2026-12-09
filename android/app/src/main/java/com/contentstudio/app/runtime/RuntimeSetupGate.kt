package com.contentstudio.app.runtime

/**
 * Prevents setup from rewriting bootstrap/Bridge files while an older Bridge
 * process may still be reading them.
 */
internal object RuntimeSetupGate {
    fun runAfterConfirmedShutdown(
        shutdownBridge: () -> Boolean,
        prepareRuntime: () -> Unit,
    ): Boolean {
        if (!shutdownBridge()) return false
        prepareRuntime()
        return true
    }

    fun shouldAllowBridgeEnsure(setupInProgress: Boolean): Boolean = !setupInProgress
}
