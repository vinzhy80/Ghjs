package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RenderStatusPollingContractTest {

    @Test
    fun failedInitialLookupMustContinueUntilBridgeResponds() {
        assertTrue(
            RenderStatusPollingContract.shouldContinue(
                isRendering = false,
                initialLookupComplete = false,
            ),
        )
    }

    @Test
    fun activeRenderKeepsPollingAfterStatusRequestFailure() {
        assertTrue(
            RenderStatusPollingContract.shouldContinue(
                isRendering = true,
                initialLookupComplete = true,
            ),
        )
    }

    @Test
    fun idleWorkspaceStopsPollingAfterSuccessfulInitialLookup() {
        assertFalse(
            RenderStatusPollingContract.shouldContinue(
                isRendering = false,
                initialLookupComplete = true,
            ),
        )
    }

    @Test
    fun connectionWarningExplainsThatProgressIsRetainedAndRetried() {
        assertEquals(
            "Tidak dapat mengambil status render: Bridge offline. Progres terakhir dipertahankan; pengecekan akan dicoba ulang otomatis.",
            RenderStatusPollingContract.connectionWarning("Bridge offline"),
        )
        assertTrue(RenderStatusPollingContract.connectionWarning(null).contains("dicoba ulang otomatis"))
    }

    @Test
    fun unknownStatusIsNotAcceptedAsACompletedInitialLookup() {
        assertFalse(RenderStatusPollingContract.isKnownStatus("partial"))
        assertTrue(
            RenderStatusPollingContract.shouldContinue(
                isRendering = false,
                initialLookupComplete = false,
            ),
        )
    }

}
