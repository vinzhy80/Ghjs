package com.contentstudio.app.runtime

import java.io.IOException

/**
 * Strict response contract for the workspace index.
 *
 * An actual empty array is a valid empty workspace list. HTTP failures,
 * missing arrays, or malformed rows are errors so callers can retain their
 * last known-good list instead of showing a false empty state.
 */
internal object WorkspaceResponseContract {
    fun parse(response: StudioApiResponse): List<WorkspaceSummary> {
        if (!response.isOk) {
            throw IOException(
                response.error.ifBlank { "Server gagal memuat daftar workspace (HTTP ${response.status})" },
            )
        }

        val array = response.optJSONArray("workspaces")
            ?: throw IOException("Respons workspace tidak berisi daftar yang valid")

        val result = ArrayList<WorkspaceSummary>(array.length())
        for (index in 0 until array.length()) {
            val item = array.optJSONObject(index)
                ?: throw IOException("Data workspace ke-${index + 1} tidak valid")
            val name = item.optString("name", "").trim()
            if (name.isBlank()) {
                throw IOException("Nama workspace ke-${index + 1} kosong")
            }
            val project = item.optJSONObject("project")
            result += WorkspaceSummary(
                name = name,
                path = item.optString("path", ""),
                filesCount = item.optInt("files_count", 0),
                updatedAt = item.optLong("updated_at", 0L),
                channelId = project?.optString("channel_id", "").orEmpty(),
                aspectRatio = project?.optString("aspect_ratio", "9:16") ?: "9:16",
                stage = project?.optString("stage", "script") ?: "script",
            )
        }
        return result
    }
}
