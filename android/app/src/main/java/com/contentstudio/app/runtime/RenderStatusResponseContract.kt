package com.contentstudio.app.runtime

internal object RenderStatusResponseContract {
    private val acceptedStatuses = setOf("idle", "running", "done", "error", "interrupted", "cancelled")

    /**
     * The Bridge returns a job object for an actual render failure (including
     * its job id). HTTP errors are ordinary error envelopes without a job id.
     * Do not confuse the two: a transport/API error must be retried by the UI.
     */
    fun validationError(status: String, jobId: String?, error: String?): String? {
        val cleanStatus = status.trim().lowercase()
        if (cleanStatus !in acceptedStatuses) {
            return error?.trim()?.takeIf { it.isNotEmpty() }
                ?: "Respons status render tidak valid"
        }
        if (cleanStatus == "error" && jobId.isNullOrBlank()) {
            return error?.trim()?.takeIf { it.isNotEmpty() }
                ?: "Bridge gagal mengambil status render"
        }
        return null
    }
}
