package com.contentstudio.app.runtime

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.IOException

class WorkspaceCreationContractTest {

    @Test
    fun usesCanonicalNameReturnedByBridgeInsteadOfUserInput() {
        val name = WorkspaceCreationContract.parse(
            WorkspaceCreationPayload(
                successful = true,
                httpStatus = 200,
                workspaceName = "my_project",
            ),
        )
        assertEquals("my_project", name)
    }

    @Test
    fun rejectsSuccessfulResponseWithoutCanonicalWorkspaceName() {
        assertThrows(IOException::class.java) {
            WorkspaceCreationContract.parse(
                WorkspaceCreationPayload(
                    successful = true,
                    httpStatus = 200,
                    workspaceName = "  ",
                ),
            )
        }
    }

    @Test
    fun preservesBridgeErrorInsteadOfTreatingCreateAsSuccessful() {
        val error = assertThrows(IOException::class.java) {
            WorkspaceCreationContract.parse(
                WorkspaceCreationPayload(
                    successful = false,
                    httpStatus = 409,
                    workspaceName = null,
                    error = "Workspace sudah ada",
                ),
            )
        }
        assertEquals("Workspace sudah ada", error.message)
    }
}
