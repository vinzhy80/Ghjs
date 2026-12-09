package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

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
}
