package com.contentstudio.app.runtime

import kotlinx.coroutines.CancellationException
import org.junit.Assert.assertFalse
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

class RefreshCancellationContractTest {

    @Test
    fun cancellationResetsLoadingAndRethrowsTheOriginalCancellation() {
        var loading = true
        val cancellation = CancellationException("Workspace screen left composition")
        val thrown = try {
            rethrowCancellationIfNeeded(cancellation) {
                loading = false
            }
            null
        } catch (error: CancellationException) {
            error
        }

        assertSame(cancellation, thrown)
        assertFalse(loading)
    }

    @Test
    fun ordinaryRefreshFailureDoesNotTriggerCancellationCallback() {
        var cancellationHandled = false

        rethrowCancellationIfNeeded(IllegalStateException("Bridge unavailable")) {
            cancellationHandled = true
        }

        assertFalse(cancellationHandled)
    }

    @Test
    fun cancellationCallbackRunsBeforeExceptionIsPropagated() {
        var cleanupCompleted = false
        var propagatedAfterCleanup = false
        val cancellation = CancellationException("Cancelled")

        try {
            rethrowCancellationIfNeeded(cancellation) {
                cleanupCompleted = true
            }
        } catch (_: CancellationException) {
            propagatedAfterCleanup = cleanupCompleted
        }

        assertTrue(propagatedAfterCleanup)
    }
}
