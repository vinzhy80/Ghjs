package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Test

class GalleryGeneralResponseContractTest {

    private val video = GalleryFileItem(
        id = "video-1",
        name = "final.mp4",
        path = "renders/final.mp4",
        fullPath = "/workspace/demo/renders/final.mp4",
        type = "video",
        size = 4096L,
        modifiedAt = 1234L,
        streamUrl = "/api/media/stream?path=renders/final.mp4",
        thumbUrl = "/api/media/thumb?path=renders/final.mp4",
    )

    @Test
    fun parsesCurrentBridgeGeneralArrayResponse() {
        val parsed = GalleryGeneralResponseContract.parse(
            GalleryGeneralResponsePayload.ArrayItems(listOf(video)),
        )

        assertEquals("Koleksi Umum", parsed.name)
        assertEquals(1, parsed.count)
        assertEquals(listOf(video), parsed.items)
    }

    @Test
    fun preservesLegacyObjectEnvelopeMetadata() {
        val parsed = GalleryGeneralResponseContract.parse(
            GalleryGeneralResponsePayload.ObjectEnvelope(
                name = "File Umum",
                count = 3,
                items = listOf(video),
            ),
        )

        assertEquals("File Umum", parsed.name)
        assertEquals(3, parsed.count)
        assertEquals(listOf(video), parsed.items)
    }

    @Test
    fun usesSafeDefaultsForEmptyArrayAndInvalidOptionalMetadata() {
        val empty = GalleryGeneralResponseContract.parse(
            GalleryGeneralResponsePayload.ArrayItems(emptyList()),
        )
        val fallback = GalleryGeneralResponseContract.parse(
            GalleryGeneralResponsePayload.ObjectEnvelope(
                name = " ",
                count = -1,
                items = listOf(video),
            ),
        )

        assertEquals(GalleryGeneralFolder(), empty)
        assertEquals("Koleksi Umum", fallback.name)
        assertEquals(1, fallback.count)
        assertEquals(listOf(video), fallback.items)
    }
}
