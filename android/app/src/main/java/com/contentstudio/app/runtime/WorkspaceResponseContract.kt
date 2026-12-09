package com.contentstudio.app.runtime

import java.io.IOException

internal data class WorkspaceIndexEntry(
    val name: String?,
    val path: String = "",
    val filesCount: Int = 0,
    val updatedAt: Long = 0L,
    val channelId: String = "",
    val aspectRatio: String = "9:16",
    val stage: String = "script",
)

internal data class WorkspaceIndexPayload(
    val successful: Boolean,
    val httpStatus: Int,
    val error: String = "",
    val entries: List<WorkspaceIndexEntry>?,
)

/**
 * Strict response contract for the workspace index.
 *
 * The Android JSON adapter is kept separate from the pure validation/mapping
 * function so JVM tests can exercise the contract without Android JSON stubs.
 * An actual empty array is valid; failures/malformed rows are not empty lists.
 */
internal object WorkspaceResponseContract {
    fun parse(response: StudioApiResponse): List<WorkspaceSummary> {
        val array = response.optJSONArray("workspaces")
        val entries = array?.let { values ->
            (0 until values.length()).map { index ->
                val item = values.optJSONObject(index)
                val project = item?.optJSONObject("project")
                WorkspaceIndexEntry(
                    name = item?.optString("name", ""),
                    path = item?.optString("path", "").orEmpty(),
                    filesCount = item?.optInt("files_count", 0) ?: 0,
                    updatedAt = item?.optLong("updated_at", 0L) ?: 0L,
                    channelId = project?.optString("channel_id", "").orEmpty(),
                    aspectRatio = project?.optString("aspect_ratio", "9:16") ?: "9:16",
                    stage = project?.optString("stage", "script") ?: "script",
                )
            }
        }
        return parse(
            WorkspaceIndexPayload(
                successful = response.isOk,
                httpStatus = response.status,
                error = response.error,
                entries = entries,
            ),
        )
    }

    fun parse(payload: WorkspaceIndexPayload): List<WorkspaceSummary> {
        if (!payload.successful) {
            throw IOException(
                payload.error.ifBlank {
                    "Server gagal memuat daftar workspace (HTTP ${payload.httpStatus})"
                },
            )
        }

        val entries = payload.entries
            ?: throw IOException("Respons workspace tidak berisi daftar yang valid")

        return entries.mapIndexed { index, item ->
            val name = item.name.orEmpty().trim()
            if (name.isBlank()) {
                throw IOException("Nama workspace ke-${index + 1} kosong atau tidak valid")
            }
            WorkspaceSummary(
                name = name,
                path = item.path,
                filesCount = item.filesCount,
                updatedAt = item.updatedAt,
                channelId = item.channelId,
                aspectRatio = item.aspectRatio,
                stage = item.stage,
            )
        }
    }
}
