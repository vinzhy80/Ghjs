package com.contentstudio.app.runtime

/**
 * Prevents a delayed first-load provider snapshot from overwriting a newer
 * provider/model selection made while the initial request was in flight.
 */
internal class InitialHubSnapshotGate {
    private var revision = 0L

    @Synchronized
    fun capture(): Long = revision

    @Synchronized
    fun recordSelection() {
        revision++
    }

    @Synchronized
    fun applyIfUnchanged(expectedRevision: Long, apply: () -> Unit): Boolean {
        if (revision != expectedRevision) return false
        revision++
        apply()
        return true
    }
}
