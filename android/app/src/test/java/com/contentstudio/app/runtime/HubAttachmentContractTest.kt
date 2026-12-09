package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream

class HubAttachmentContractTest {

    @Test
    fun failedOrBlankBridgeUploadNeverBecomesAnAttachmentPath() {
        val failed = HubAttachmentContract.resolveUpload(null, "draft.pdf")
        assertTrue(failed is HubAttachmentContract.UploadResult.Rejected)
        assertTrue((failed as HubAttachmentContract.UploadResult.Rejected).message.contains("draft.pdf"))

        val blank = HubAttachmentContract.resolveUpload("   ", "clip.mp4")
        assertTrue(blank is HubAttachmentContract.UploadResult.Rejected)
    }

    @Test
    fun onlyBridgeReturnedPathIsAccepted() {
        val uploaded = HubAttachmentContract.resolveUpload(
            "/data/data/com.termux/files/home/ContentStudio/workspaces/_attachments/123_photo.jpg",
            "photo.jpg",
        )
        assertTrue(uploaded is HubAttachmentContract.UploadResult.Uploaded)
        assertEquals(
            "/data/data/com.termux/files/home/ContentStudio/workspaces/_attachments/123_photo.jpg",
            (uploaded as HubAttachmentContract.UploadResult.Uploaded).bridgePath,
        )
    }

    @Test
    fun pickerContractOnlyAdvertisesBridgeSupportedMediaAndSizeLimit() {
        assertEquals(listOf("image/*", "video/*"), HubAttachmentContract.supportedMimeTypes.toList())
        assertEquals(25 * 1024 * 1024, HubAttachmentContract.MAX_BYTES)
    }
    @Test
    fun boundedStagingCopiesValidFilesWithoutUnboundedReads() {
        val output = ByteArrayOutputStream()
        val copied = HubAttachmentContract.copyWithinLimit(
            ByteArrayInputStream(byteArrayOf(1, 2, 3, 4)),
            output,
            maxBytes = 4,
        )
        assertEquals(4L, copied)
        assertEquals(listOf<Byte>(1, 2, 3, 4), output.toByteArray().toList())
    }

    @Test
    fun boundedStagingRejectsOversizedAndEmptyFiles() {
        val oversizedOutput = ByteArrayOutputStream()
        val oversized = HubAttachmentContract.copyWithinLimit(
            ByteArrayInputStream(ByteArray(10) { it.toByte() }),
            oversizedOutput,
            maxBytes = 4,
        )
        assertEquals(null, oversized)
        assertTrue(oversizedOutput.size() <= 4)

        val empty = HubAttachmentContract.copyWithinLimit(
            ByteArrayInputStream(byteArrayOf()),
            ByteArrayOutputStream(),
            maxBytes = 4,
        )
        assertEquals(null, empty)
    }

}
