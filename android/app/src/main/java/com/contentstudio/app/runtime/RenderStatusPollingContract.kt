package com.contentstudio.app.runtime

/**
 * Retry policy for the render-status endpoint.
 *
 * The first lookup must keep retrying until the Bridge responds. Once a render
 * is active, status polling continues through transient request failures so
 * that a transport outage is not mistaken for a completed/failed render.
 */
internal object RenderStatusPollingContract {
    const val RETRY_INTERVAL_MS: Long = 1_500L
    private val knownStatuses = setOf("idle", "running", "done", "error", "interrupted", "cancelled")

    fun isKnownStatus(status: String): Boolean =
        status.trim().lowercase() in knownStatuses

    fun shouldContinue(isRendering: Boolean, initialLookupComplete: Boolean): Boolean =
        isRendering || !initialLookupComplete

    fun connectionWarning(reason: String?): String {
        val detail = reason?.trim()?.takeIf { it.isNotEmpty() }
        return if (detail == null) {
            "Tidak dapat mengambil status render. Progres terakhir dipertahankan; pengecekan akan dicoba ulang otomatis."
        } else {
            "Tidak dapat mengambil status render: $detail. Progres terakhir dipertahankan; pengecekan akan dicoba ulang otomatis."
        }
    }

    fun missingActiveJobWarning(): String =
        "Bridge belum melaporkan job render aktif. Progres terakhir dipertahankan; status akan diperiksa ulang."
}
