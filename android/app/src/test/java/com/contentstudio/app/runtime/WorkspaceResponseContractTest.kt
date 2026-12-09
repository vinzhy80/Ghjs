package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.IOException

class WorkspaceResponseContractTest {

    @Test
    fun parsesAValidEmptyWorkspaceListAsEmpty() {
        val payload = WorkspaceIndexPayload(
            successful = true,
            httpStatus = 200,
            entries = emptyList(),
        )
        assertEquals(emptyList<WorkspaceSummary>(), WorkspaceResponseContract.parse(payload))
    }

    @Test
    fun parsesWorkspaceMetadataFromSuccessfulResponse() {
        val payload = WorkspaceIndexPayload(
            successful = true,
            httpStatus = 200,
            entries = listOf(
                WorkspaceIndexEntry(
                    name = "demo",
                    path = "/workspaces/demo",
                    filesCount = 3,
                    updatedAt = 1234,
                    channelId = "news",
                    aspectRatio = "16:9",
                    stage = "render",
                ),
            ),
        )
        val parsed = WorkspaceResponseContract.parse(payload)
        assertEquals(1, parsed.size)
        assertEquals("demo", parsed.single().name)
        assertEquals(3, parsed.single().filesCount)
        assertEquals("news", parsed.single().channelId)
        assertEquals("16:9", parsed.single().aspectRatio)
        assertEquals("render", parsed.single().stage)
    }

    @Test
    fun rejectsHttpFailuresInsteadOfReturningAnEmptyList() {
        val payload = WorkspaceIndexPayload(
            successful = false,
            httpStatus = 503,
            error = "Bridge offline",
            entries = null,
        )
        val error = assertThrows(IOException::class.java) {
            WorkspaceResponseContract.parse(payload)
        }
        assertEquals("Bridge offline", error.message)
    }

    @Test
    fun rejectsMissingWorkspaceArrayAndMalformedRows() {
        val missing = WorkspaceIndexPayload(
            successful = true,
            httpStatus = 200,
            entries = null,
        )
        assertThrows(IOException::class.java) { WorkspaceResponseContract.parse(missing) }

        val malformed = WorkspaceIndexPayload(
            successful = true,
            httpStatus = 200,
            entries = listOf(WorkspaceIndexEntry(name = null)),
        )
        assertThrows(IOException::class.java) { WorkspaceResponseContract.parse(malformed) }
    }
}
