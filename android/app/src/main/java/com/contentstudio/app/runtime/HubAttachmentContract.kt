package com.contentstudio.app.runtime

/**
 * Contract shared by the chat attachment picker and the Bridge upload endpoint.
 * The Bridge stores accepted media under its own workspace tree; app-private cache
 * paths and display names are not valid attachment references for the Agent process.
 */
internal object HubAttachmentContract {
    const val MAX_BYTES: Int = 25 * 1024 * 1024
    val supportedMimeTypes: Array<String> = arrayOf("image/*", "video/*")

    sealed interface UploadResult {
        data class Uploaded(val bridgePath: String) : UploadResult
        data class Rejected(val message: String) : UploadResult
    }

    fun resolveUpload(remotePath: String?, displayName: String): UploadResult {
        val path = remotePath?.trim().orEmpty()
        if (path.isNotEmpty()) return UploadResult.Uploaded(path)

        val label = displayName.trim().ifBlank { "file" }
        return UploadResult.Rejected(
            "Gagal mengunggah $label. Lampiran chat mendukung gambar atau video hingga 25 MB. Periksa file/koneksi lalu coba lagi."
        )
    }
}
