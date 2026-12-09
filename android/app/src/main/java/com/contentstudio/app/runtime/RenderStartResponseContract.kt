package com.contentstudio.app.runtime

internal object RenderStartResponseContract {
    fun validationError(status: String, jobId: String?, error: String?): String? {
        if (status.trim().lowercase() != "ok") {
            return error?.trim()?.takeIf { it.isNotEmpty() } ?: "Bridge menolak permintaan render"
        }
        return jobId
            ?.trim()
            ?.takeIf { it.isNotEmpty() }
            ?.let { null }
            ?: "Bridge tidak mengembalikan identitas job render"
    }
}
