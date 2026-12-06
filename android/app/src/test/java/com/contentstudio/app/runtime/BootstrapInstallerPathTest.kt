package com.contentstudio.app.runtime

import java.io.File
import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class BootstrapInstallerPathTest {
    @Test
    fun acceptsNestedArchiveEntriesInsideStagingRoot() {
        val root = File(System.getProperty("java.io.tmpdir"), "bootstrap-safe-test")
        val resolved = resolveBootstrapArchivePath(root, "usr/bin/python")
        assertEquals(File(root.canonicalFile, "usr/bin/python").path, resolved.path)
    }

    @Test
    fun rejectsParentTraversal() {
        val root = File(System.getProperty("java.io.tmpdir"), "bootstrap-safe-test")
        assertThrows(IOException::class.java) {
            resolveBootstrapArchivePath(root, "../../outside.txt")
        }
    }

    @Test
    fun rejectsAbsolutePaths() {
        val root = File(System.getProperty("java.io.tmpdir"), "bootstrap-safe-test")
        assertThrows(IOException::class.java) {
            resolveBootstrapArchivePath(root, "/data/local/tmp/outside.txt")
        }
    }

    @Test
    fun rejectsWindowsStyleTraversal() {
        val root = File(System.getProperty("java.io.tmpdir"), "bootstrap-safe-test")
        assertThrows(IOException::class.java) {
            resolveBootstrapArchivePath(root, "usr\\..\\outside.txt")
        }
    }
}
