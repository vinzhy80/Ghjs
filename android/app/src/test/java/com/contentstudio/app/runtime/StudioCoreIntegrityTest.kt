package com.contentstudio.app.runtime

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class StudioCoreIntegrityTest {
    @Test
    fun completeCoreContainsEveryRequiredNonEmptyModule() {
        val root = Files.createTempDirectory("studio-core-valid-").toFile()
        try {
            REQUIRED_STUDIO_CORE_FILES.forEach { relative ->
                val file = File(root, relative)
                assertTrue("Cannot create ${file.parentFile}", file.parentFile?.mkdirs() == true || file.parentFile?.isDirectory == true)
                file.writeText("verified")
            }

            assertTrue(missingStudioCoreFiles(root).isEmpty())
        } finally {
            root.deleteRecursively()
        }
    }

    @Test
    fun missingAndEmptyCoreFilesAreReported() {
        val root = Files.createTempDirectory("studio-core-incomplete-").toFile()
        try {
            val emptyRequiredFile = REQUIRED_STUDIO_CORE_FILES.first()
            val emptyFile = File(root, emptyRequiredFile)
            assertTrue("Cannot create ${emptyFile.parentFile}", emptyFile.parentFile?.mkdirs() == true || emptyFile.parentFile?.isDirectory == true)
            emptyFile.writeText("")

            assertEquals(REQUIRED_STUDIO_CORE_FILES, missingStudioCoreFiles(root))
            REQUIRED_STUDIO_CORE_FILES.drop(1).forEach { relative ->
                val file = File(root, relative)
                assertTrue("Cannot create ${file.parentFile}", file.parentFile?.mkdirs() == true || file.parentFile?.isDirectory == true)
                file.writeText("verified")
            }
            assertEquals(listOf(emptyRequiredFile), missingStudioCoreFiles(root))
        } finally {
            root.deleteRecursively()
        }
    }
}
