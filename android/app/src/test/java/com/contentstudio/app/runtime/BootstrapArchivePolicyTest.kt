package com.contentstudio.app.runtime

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class BootstrapArchivePolicyTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun acceptsNormalNestedArchiveEntries() {
        val root = temporaryFolder.newFolder("staging")
        val result = BootstrapArchivePolicy.resolveEntryFile(root, "bin/bash")
        assertEquals(File(root, "bin/bash").canonicalFile, result)
    }

    @Test
    fun rejectsParentTraversalAndAbsolutePaths() {
        val root = temporaryFolder.newFolder("staging")
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.resolveEntryFile(root, "../outside")
        }
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.resolveEntryFile(root, "/tmp/outside")
        }
    }

    @Test
    fun rejectsWindowsSeparatorsAndDrivePaths() {
        val root = temporaryFolder.newFolder("staging")
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.resolveEntryFile(root, "..\\outside")
        }
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.resolveEntryFile(root, "C:/outside")
        }
    }

    @Test
    fun rejectsExistingSymlinkThatEscapesStaging() {
        val root = temporaryFolder.newFolder("staging")
        val outside = temporaryFolder.newFolder("outside")
        Files.createSymbolicLink(File(root, "escape").toPath(), outside.toPath())
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.resolveEntryFile(root, "escape/secret.txt")
        }
    }

    @Test
    fun acceptsSymlinkTargetInsideStaging() {
        val root = temporaryFolder.newFolder("staging")
        val prefix = temporaryFolder.newFolder("prefix")
        val link = File(root, "bin/sh")
        val target = BootstrapArchivePolicy.validateSymlinkTarget(
            root,
            prefix,
            link,
            "bash",
            "/data/data/com.termux/files/usr",
        )
        assertEquals("bash", target)
    }

    @Test
    fun rewritesTermuxPrefixToPrivateApplicationPrefix() {
        val root = temporaryFolder.newFolder("staging")
        val prefix = temporaryFolder.newFolder("prefix")
        val link = File(root, "bin/sh")
        val target = BootstrapArchivePolicy.validateSymlinkTarget(
            root,
            prefix,
            link,
            "/data/data/com.termux/files/usr/bin/bash",
            "/data/data/com.termux/files/usr",
        )
        assertEquals(File(prefix, "bin/bash").canonicalPath, File(target).canonicalPath)
    }

    @Test
    fun acceptsAndroidSystemLibrarySymlinkTargets() {
        val root = temporaryFolder.newFolder("staging")
        val prefix = temporaryFolder.newFolder("prefix")
        val link = File(root, "lib/libc.so")
        val target = BootstrapArchivePolicy.validateSymlinkTarget(
            root,
            prefix,
            link,
            "/system/lib64/libc.so",
            "/data/data/com.termux/files/usr",
        )
        assertEquals("/system/lib64/libc.so", target)
    }

    @Test
    fun rejectsSymlinkTargetsOutsideAllowedRoots() {
        val root = temporaryFolder.newFolder("staging")
        val prefix = temporaryFolder.newFolder("prefix")
        val link = File(root, "bin/sh")
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.validateSymlinkTarget(
                root,
                prefix,
                link,
                "/tmp/attacker",
                "/data/data/com.termux/files/usr",
            )
        }
    }

    @Test
    fun acceptsHttpsAptSourcesAndRewritesPackageNamespace() {
        val sources = "# comment http://ignored.example\ndeb https://packages.termux.dev/apt/termux-main stable main"
        val result = BootstrapArchivePolicy.requireSecureAptSources(sources)
        assertEquals(
            "# comment http://ignored.example\ndeb https://packages.termux.dev/apt/termux-main stable main",
            result,
        )
    }

    @Test
    fun rejectsActiveHttpAptSources() {
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.requireSecureAptSources(
                "deb http://packages.example/apt stable main",
            )
        }
    }

    @Test
    fun rejectsRelativeSymlinkTargetsThatEscapeStaging() {
        val root = temporaryFolder.newFolder("staging")
        val prefix = temporaryFolder.newFolder("prefix")
        val link = File(root, "bin/sh")
        assertThrows(IllegalArgumentException::class.java) {
            BootstrapArchivePolicy.validateSymlinkTarget(
                root,
                prefix,
                link,
                "../../../../tmp/attacker",
                "/data/data/com.termux/files/usr",
            )
        }
    }
}
