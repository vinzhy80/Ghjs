package com.contentstudio.app.runtime

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class BootstrapInstallerPathTest {
    @Test
    fun acceptsNormalArchiveEntries() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        try {
            val resolved = BootstrapInstaller.resolveArchiveEntryPath(root, "bin/ffmpeg")
            assertEquals(File(root.canonicalFile, "bin/ffmpeg"), resolved)
        } finally {
            root.deleteRecursively()
        }
    }

    @Test
    fun rejectsParentTraversalAndAbsolutePaths() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        try {
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "../outside.txt")
            }
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "/tmp/outside.txt")
            }
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "nested/../outside.txt")
            }
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "C:/outside.txt")
            }
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "nested\\\\outside.txt")
            }
        } finally {
            root.deleteRecursively()
        }
    }

    @Test
    fun rejectsTraversalThroughExistingSymlink() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        val outside = Files.createTempDirectory("bootstrap-outside").toFile()
        try {
            Files.createSymbolicLink(File(root, "pivot").toPath(), outside.toPath())
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "pivot/escaped.txt")
            }
        } finally {
            root.deleteRecursively()
            outside.deleteRecursively()
        }
    }
}
