package com.contentstudio.app.runtime

import java.io.IOException

internal data class WorkspaceCreationPayload(
    val successful: Boolean,
    val httpStatus: Int,
    val workspaceName: String?,
    val error: String = "",
)

/**
 * A successful create response must contain the canonical name assigned by
 * Bridge. Do not navigate using the unsanitized user input.
 */
internal object WorkspaceCreationContract {
    fun parse(payload: WorkspaceCreationPayload): String {
        if (!payload.successful) {
            throw IOException(
                payload.error.ifBlank {
                    "Workspace gagal dibuat (HTTP ${payload.httpStatus})"
                },
            )
        }
        return payload.workspaceName
            ?.trim()
            ?.takeIf { it.isNotEmpty() }
            ?: throw IOException("Bridge tidak mengembalikan nama workspace yang valid")
    }
}
