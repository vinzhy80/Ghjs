package com.contentstudio.app.runtime

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.IOException

class WorkspaceResponseContractTest {

    @Test
    fun parsesAValidEmptyWorkspaceListAsEmpty() {
        val response = StudioApiResponse(
            status = 200,
            body = JSONObject("""{"status":"ok","workspaces":[]}"""),
        )
        assertEquals(emptyList<WorkspaceSummary>(), WorkspaceResponseContract.parse(response))
    }

    @Test
    fun parsesWorkspaceMetadataFromSuccessfulResponse() {
        val response = StudioApiResponse(
            status = 200,
            body = JSONObject(
                """{"status":"ok","workspaces":[{"name":"demo","path":"/workspaces/demo","files_count":3,"updated_at":1234,"project":{"channel_id":"news","aspect_ratio":"16:9","stage":"render"}}]}""",
            ),
        )
        val parsed = WorkspaceResponseContract.parse(response)
        assertEquals(1, parsed.size)
        assertEquals("demo", parsed.single().name)
        assertEquals(3, parsed.single().filesCount)
        assertEquals("news", parsed.single().channelId)
        assertEquals("16:9", parsed.single().aspectRatio)
        assertEquals("render", parsed.single().stage)
    }

    @Test
    fun rejectsHttpFailuresInsteadOfReturningAnEmptyList() {
        val response = StudioApiResponse(
            status = 503,
            body = JSONObject("""{"status":"error","error":"Bridge offline"}"""),
        )
        val error = assertThrows(IOException::class.java) {
            WorkspaceResponseContract.parse(response)
        }
        assertEquals("Bridge offline", error.message)
    }

    @Test
    fun rejectsMissingWorkspaceArrayAndMalformedRows() {
        val missing = StudioApiResponse(200, JSONObject("""{"status":"ok"}"""))
        assertThrows(IOException::class.java) { WorkspaceResponseContract.parse(missing) }

        val malformed = StudioApiResponse(
            200,
            JSONObject("""{"status":"ok","workspaces":[{"path":"/tmp/no-name"}]}"""),
        )
        assertThrows(IOException::class.java) { WorkspaceResponseContract.parse(malformed) }
    }
}
