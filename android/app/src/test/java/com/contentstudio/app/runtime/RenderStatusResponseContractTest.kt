package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class RenderStatusResponseContractTest {

    @Test
    fun acceptsIdleResponseWithoutJobId() {
        assertNull(RenderStatusResponseContract.validationError("idle", null, null))
    }

    @Test
    fun acceptsActiveAndSuccessfulJobResponsesWithIds() {
        assertNull(RenderStatusResponseContract.validationError("running", "job-1", null))
        assertNull(RenderStatusResponseContract.validationError("done", "job-1", null))
        assertNull(RenderStatusResponseContract.validationError("cancelled", "job-1", null))
    }

    @Test
    fun acceptsActualRenderFailureWhenJobIdentityIsPresent() {
        assertNull(RenderStatusResponseContract.validationError("error", "job-1", "FFmpeg exited"))
    }

    @Test
    fun rejectsNonIdleJobStatusesWithoutIdentity() {
        listOf("running", "done", "interrupted", "cancelled").forEach { status ->
            assertEquals(
                "Respons status render tidak memiliki identitas job",
                RenderStatusResponseContract.validationError(status, null, null),
            )
        }
    }

    @Test
    fun rejectsHttpErrorEnvelopeThatHasNoJobIdentity() {
        assertEquals(
            "Bridge offline",
            RenderStatusResponseContract.validationError("error", null, "Bridge offline"),
        )
    }

    @Test
    fun rejectsUnknownOrMissingStatus() {
        assertEquals(
            "Respons status render tidak valid",
            RenderStatusResponseContract.validationError("", null, null),
        )
        assertEquals(
            "bridge returned unknown state",
            RenderStatusResponseContract.validationError("unknown", null, "bridge returned unknown state"),
        )
    }
}
