package com.contentstudio.app.runtime

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class SafeZipEntryTargetTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun resolvesRegularEntriesInsideExtractionRoot() {
        val root = temporaryFolder.newFolder("root")
        val target = LinuxRuntimeManager.safeZipEntryTarget(root, "engine/modules/worker.py")
        assertEquals(File(root, "engine/modules/worker.py").canonicalFile, target)
    }

    @Test
    fun rejectsTraversalAbsoluteAndAmbiguousPaths() {
        val root = temporaryFolder.newFolder("root")
        listOf(
            "../outside.txt",
            "engine/../../outside.txt",
            "/tmp/outside.txt",
            "C:/outside.txt",
            "engine\\\\outside.txt",
            "engine//worker.py",
            "engine/./worker.py",
        ).forEach { entry ->
            try {
                LinuxRuntimeManager.safeZipEntryTarget(root, entry)
                fail("Expected unsafe ZIP entry to be rejected: $entry")
            } catch (_: IllegalArgumentException) {
                // Expected: invalid or escaping archive entry.
            }
        }
    }

    @Test
    fun rejectsExistingSymlinkParentThatEscapesExtractionRoot() {
        val root = temporaryFolder.newFolder("root")
        val outside = temporaryFolder.newFolder("outside")
        Files.createSymbolicLink(File(root, "redirect").toPath(), outside.toPath())

        try {
            LinuxRuntimeManager.safeZipEntryTarget(root, "redirect/payload.txt")
            fail("Expected symlink escape to be rejected")
        } catch (_: IllegalArgumentException) {
            // Expected: canonical target resolves outside root.
        }
    }
}
