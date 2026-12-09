package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class RenderStartResponseContractTest {

    @Test
    fun acceptsSuccessfulRenderStartOnlyWithNonEmptyJobId() {
        assertNull(RenderStartResponseContract.validationError("ok", "render_123", null))
    }

    @Test
    fun rejectsSuccessEnvelopeWithoutJobId() {
        assertEquals(
            "Bridge tidak mengembalikan identitas job render",
            RenderStartResponseContract.validationError("ok", null, null),
        )
        assertEquals(
            "Bridge tidak mengembalikan identitas job render",
            RenderStartResponseContract.validationError("ok", "  ", null),
        )
    }

    @Test
    fun preservesBridgeStartError() {
        assertEquals(
            "Tidak ada adegan untuk dirender",
            RenderStartResponseContract.validationError("error", null, "Tidak ada adegan untuk dirender"),
        )
    }

    @Test
    fun rejectsUnknownStatusEnvelope() {
        assertEquals(
            "Bridge menolak permintaan render",
            RenderStartResponseContract.validationError("pending", "render_123", null),
        )
    }
}
