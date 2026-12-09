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
    fun acceptsManifestLinkPathsPrefixedWithCurrentDirectorySegments() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        try {
            val leadingDot = BootstrapInstaller.resolveArchiveEntryPath(
                root,
                "./etc/apt/trusted.gpg.d/thunder-coding.gpg",
            )
            val embeddedDot = BootstrapInstaller.resolveArchiveEntryPath(
                root,
                "etc/./apt/trusted.gpg.d/thunder-coding.gpg",
            )
            val directoryEntry = BootstrapInstaller.resolveArchiveEntryPath(
                root,
                "./etc/apt/",
            )

            assertEquals(
                File(root.canonicalFile, "etc/apt/trusted.gpg.d/thunder-coding.gpg"),
                leadingDot,
            )
            assertEquals(leadingDot, embeddedDot)
            assertEquals(File(root.canonicalFile, "etc/apt"), directoryEntry)
        } finally {
            root.deleteRecursively()
        }
    }

    @Test
    fun rejectsParentTraversalEvenWhenPrefixedByCurrentDirectory() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        try {
            listOf(
                "../outside.txt",
                "./../outside.txt",
                "./etc/../../outside.txt",
                "nested/../outside.txt",
            ).forEach { entry ->
                assertThrows(IllegalArgumentException::class.java) {
                    BootstrapInstaller.resolveArchiveEntryPath(root, entry)
                }
            }
        } finally {
            root.deleteRecursively()
        }
    }

    @Test
    fun rejectsAbsolutePathsAndWindowsDrivePaths() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        try {
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.resolveArchiveEntryPath(root, "/tmp/outside.txt")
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
    fun acceptsRelativeSymlinkTargetsThatRemainInsideStaging() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        val link = File(root, "bin/tool")
        val prefix = File(root.parentFile, "final-prefix")
        try {
            val result = BootstrapInstaller.validateSymlinkTarget(
                root,
                link,
                "../lib/tool-real",
                prefix,
            )
            assertEquals("../lib/tool-real", result)
        } finally {
            root.deleteRecursively()
            prefix.deleteRecursively()
        }
    }

    @Test
    fun acceptsAbsoluteSymlinkTargetsInsideFinalAppPrefix() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        val prefix = Files.createTempDirectory("bootstrap-final-prefix").toFile()
        try {
            val target = File(prefix, "lib/libc.so").absolutePath
            val result = BootstrapInstaller.validateSymlinkTarget(
                root,
                File(root, "bin/libc.so"),
                target,
                prefix,
            )
            assertEquals(target, result)
        } finally {
            root.deleteRecursively()
            prefix.deleteRecursively()
        }
    }

    @Test
    fun rejectsRelativeSymlinkTargetThatEscapesStaging() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        val prefix = Files.createTempDirectory("bootstrap-final-prefix").toFile()
        try {
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.validateSymlinkTarget(
                    root,
                    File(root, "bin/tool"),
                    "../../../../../../etc/passwd",
                    prefix,
                )
            }
        } finally {
            root.deleteRecursively()
            prefix.deleteRecursively()
        }
    }

    @Test
    fun rejectsAbsoluteSymlinkTargetsOutsideFinalPrefixAndSiblingPrefixNames() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        val prefix = Files.createTempDirectory("bootstrap-prefix").toFile()
        val sibling = File(prefix.parentFile, prefix.name + "-escape")
        try {
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.validateSymlinkTarget(
                    root,
                    File(root, "bin/tool"),
                    "/etc/passwd",
                    prefix,
                )
            }
            assertThrows(IllegalArgumentException::class.java) {
                BootstrapInstaller.validateSymlinkTarget(
                    root,
                    File(root, "bin/tool"),
                    File(sibling, "payload").absolutePath,
                    prefix,
                )
            }
        } finally {
            root.deleteRecursively()
            prefix.deleteRecursively()
            sibling.deleteRecursively()
        }
    }

    @Test
    fun rejectsMalformedSymlinkTargets() {
        val root = Files.createTempDirectory("bootstrap-root").toFile()
        val prefix = Files.createTempDirectory("bootstrap-final-prefix").toFile()
        try {
            listOf("", "bad\\u0000target", "bad\\\\target").forEach { target ->
                assertThrows(IllegalArgumentException::class.java) {
                    BootstrapInstaller.validateSymlinkTarget(
                        root,
                        File(root, "bin/tool"),
                        target,
                        prefix,
                    )
                }
            }
        } finally {
            root.deleteRecursively()
            prefix.deleteRecursively()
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
