package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class InitialHubSnapshotGateTest {
    @Test
    fun firstLoadAppliesWhenNoNewerSelectionExists() {
        val gate = InitialHubSnapshotGate()
        val revision = gate.capture()
        var applied = false

        assertTrue(gate.applyIfUnchanged(revision) { applied = true })
        assertTrue(applied)
        assertEquals(revision + 1, gate.capture())
    }

    @Test
    fun delayedFirstLoadCannotOverwriteNewerUserSelection() {
        val gate = InitialHubSnapshotGate()
        val initialRevision = gate.capture()
        gate.recordSelection()
        var staleSnapshotApplied = false

        assertFalse(gate.applyIfUnchanged(initialRevision) { staleSnapshotApplied = true })
        assertFalse(staleSnapshotApplied)
    }

    @Test
    fun initialSnapshotCanOnlyBeAppliedOnce() {
        val gate = InitialHubSnapshotGate()
        val revision = gate.capture()

        assertTrue(gate.applyIfUnchanged(revision) {})
        assertFalse(gate.applyIfUnchanged(revision) {})
    }
}
