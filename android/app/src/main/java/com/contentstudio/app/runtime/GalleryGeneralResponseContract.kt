package com.contentstudio.app.runtime

/**
 * The Bridge's current /api/gallery/tree contract exposes `general` as an
 * array. Older Android code expected an object containing an `items` array.
 * Keep the two supported wire shapes explicit so a server evolution cannot
 * silently empty or break the user's Gallery.
 */
internal sealed interface GalleryGeneralResponsePayload {
    data class ArrayItems(
        val items: List<GalleryFileItem>,
    ) : GalleryGeneralResponsePayload

    data class ObjectEnvelope(
        val name: String?,
        val count: Int?,
        val items: List<GalleryFileItem>,
    ) : GalleryGeneralResponsePayload
}

internal object GalleryGeneralResponseContract {
    fun parse(payload: GalleryGeneralResponsePayload): GalleryGeneralFolder =
        when (payload) {
            is GalleryGeneralResponsePayload.ArrayItems -> GalleryGeneralFolder(
                name = "Koleksi Umum",
                count = payload.items.size,
                items = payload.items,
            )
            is GalleryGeneralResponsePayload.ObjectEnvelope -> GalleryGeneralFolder(
                name = payload.name?.takeIf { it.isNotBlank() } ?: "Koleksi Umum",
                count = payload.count?.takeIf { it >= 0 } ?: payload.items.size,
                items = payload.items,
            )
        }
}
