package com.contentstudio.app.runtime

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class BootstrapInstallerPathTest {
    private class GeneratedInputStream(
        header: String,
        private var tailRemaining: Long,
    ) : InputStream() {
        private val headerBytes = header.toByteArray(Charsets.UTF_8)
        private var headerOffset = 0
        var tailBytesRead: Long = 0
            private set

        override fun read(): Int {
            if (headerOffset < headerBytes.size) {
                return headerBytes[headerOffset++].toInt() and 0xff
            }
            if (tailRemaining <= 0) return -1
            tailRemaining--
            tailBytesRead++
            return 'x'.code
        }
    }

    private class CountingOutputStream : OutputStream() {
        var byteCount: Long = 0
            private set
        private var capturingFirstLine = true
        private val firstLineBytes = ByteArrayOutputStream()

        val firstLine: String
            get() = firstLineBytes.toString(Charsets.UTF_8.name())

        override fun write(value: Int) {
            byteCount++
            if (capturingFirstLine) {
                if (value == '\n'.code) {
                    capturingFirstLine = false
                } else {
                    firstLineBytes.write(value)
                }
            }
        }

        override fun write(buffer: ByteArray, offset: Int, length: Int) {
            byteCount += length
            if (capturingFirstLine) {
                for (index in offset until offset + length) {
                    val value = buffer[index].toInt() and 0xff
                    if (value == '\n'.code) {
                        capturingFirstLine = false
                        break
                    }
                    firstLineBytes.write(value)
                }
            }
        }
    }

    @Test
    fun rejectsBinaryPrefixWithoutReadingTheWholeExecutable() {
        var readCount = 0
        val binaryPrefix = object : InputStream() {
            override fun read(): Int {
                readCount++
                if (readCount > 2) throw AssertionError("Binary payload was read past its two-byte marker")
                return if (readCount == 1) '#'.code else 'x'.code
            }
        }

        assertFalse(hasBootstrapShebang(binaryPrefix))
        assertEquals(2, readCount)
    }

    @Test
    fun rewritesOnlyShebangLineAndStreamsLargeExecutablePayload() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val tailSize = 24L * 1024L * 1024L
        val input = GeneratedInputStream("#!/usr/bin/env python3\n", tailSize)
        val output = CountingOutputStream()

        assertTrue(rewriteBootstrapShebangStream(input, output, prefix))
        assertEquals(tailSize, input.tailBytesRead)
        assertEquals(
            "#!$prefix/bin/env python3",
            output.firstLine,
        )
        assertEquals(
            "#!$prefix/bin/env python3\n".toByteArray(Charsets.UTF_8).size.toLong() + tailSize,
            output.byteCount,
        )
    }

    @Test
    fun leavesUnchangedShebangStreamWithoutWritingReplacement() {
        val prefix = "/data/user/0/com.contentstudio.app/files/usr"
        val input = ByteArrayInputStream("#!$prefix/bin/env python3\nprint('ok')\n".toByteArray())
        val output = ByteArrayOutputStream()

        assertFalse(rewriteBootstrapShebangStream(input, output, prefix))
        assertEquals(0, output.size())
    }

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
