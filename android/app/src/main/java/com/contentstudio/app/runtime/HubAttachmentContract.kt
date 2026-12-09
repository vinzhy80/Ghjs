package com.contentstudio.app.runtime

import java.io.InputStream
import java.io.OutputStream

/**
 * Contract shared by the chat attachment picker and the Bridge upload endpoint.
 * The Bridge stores accepted media under its own workspace tree; app-private cache
 * paths and display names are not valid attachment references for the Agent process.
 */
internal object HubAttachmentContract {
    const val MAX_BYTES: Int = 25 * 1024 * 1024
    val supportedMimeTypes: Array<String> = arrayOf("image/*", "video/*")

    /**
     * Copy at most [MAX_BYTES] into a temporary staging file.
     * A null result means empty input or the size limit was exceeded; callers
     * must discard the partial staging file and must not upload it.
     */
    fun copyWithinLimit(
        input: InputStream,
        output: OutputStream,
        maxBytes: Int = MAX_BYTES,
    ): Long? {
        if (maxBytes <= 0) return null
        val buffer = ByteArray(8 * 1024)
        var total = 0L
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            if (count == 0) continue
            if (total + count > maxBytes.toLong()) return null
            output.write(buffer, 0, count)
            total += count
        }
        return total.takeIf { it > 0L }
    }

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
