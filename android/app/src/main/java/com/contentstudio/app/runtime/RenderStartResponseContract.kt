package com.contentstudio.app.runtime

internal object RenderStartResponseContract {
    fun validationError(status: String, jobId: String?, error: String?): String? {
        if (status.trim().lowercase() != "ok") {
            return error?.trim()?.takeIf { it.isNotEmpty() } ?: "Bridge menolak permintaan render"
        }
        val cleanJobId = jobId?.trim()
        return if (cleanJobId.isNullOrEmpty()) {
            "Bridge tidak mengembalikan identitas job render"
        } else {
            null
        }
    }
}
