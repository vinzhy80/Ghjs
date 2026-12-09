package com.contentstudio.app.runtime

import java.io.File
import java.nio.file.Files
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BootstrapHealthTest {
    private fun createHealthyPrefix(): File {
        val prefix = Files.createTempDirectory("contentstudio-bootstrap").toFile()
        listOf("bin/sh", "bin/apt", "bin/dpkg").forEach { relative ->
            val file = File(prefix, relative)
            file.parentFile?.mkdirs()
            file.writeText("#!/bin/sh\nexit 0\n")
            file.setExecutable(true, false)
        }
        listOf("etc/apt/apt.conf", "var/lib/dpkg/status").forEach { relative ->
            val file = File(prefix, relative)
            file.parentFile?.mkdirs()
            file.writeText("# acceptance fixture\n")
        }
        return prefix
    }

    @Test
    fun acceptsCompleteBootstrapWithExecutableCoreAndPackageState() {
        val prefix = createHealthyPrefix()
        try {
            assertTrue(isBootstrapHealthy(prefix))
        } finally {
            prefix.deleteRecursively()
        }
    }

    @Test
    fun rejectsBootstrapWhenPackageManagerBinaryIsMissing() {
        val prefix = createHealthyPrefix()
        try {
            File(prefix, "bin/dpkg").delete()
            assertFalse(isBootstrapHealthy(prefix))
        } finally {
            prefix.deleteRecursively()
        }
    }

    @Test
    fun rejectsBrokenRequiredShellSymlink() {
        val prefix = createHealthyPrefix()
        try {
            File(prefix, "bin/sh").delete()
            Files.createSymbolicLink(File(prefix, "bin/sh").toPath(), File(prefix, "bin/missing-shell").toPath())
            assertFalse(isBootstrapHealthy(prefix))
        } finally {
            prefix.deleteRecursively()
        }
    }

    @Test
    fun rejectsRequiredExecutableSymlinkEscapingPrivatePrefix() {
        val prefix = createHealthyPrefix()
        val outside = Files.createTempDirectory("contentstudio-bootstrap-outside").toFile()
        try {
            val outsideTool = File(outside, "apt")
            outsideTool.writeText("#!/bin/sh\nexit 0\n")
            outsideTool.setExecutable(true, false)
            File(prefix, "bin/apt").delete()
            Files.createSymbolicLink(File(prefix, "bin/apt").toPath(), outsideTool.toPath())
            assertFalse(isBootstrapHealthy(prefix))
        } finally {
            prefix.deleteRecursively()
            outside.deleteRecursively()
        }
    }

    @Test
    fun rejectsMissingDpkgStateEvenWhenShellExists() {
        val prefix = createHealthyPrefix()
        try {
            File(prefix, "var/lib/dpkg/status").delete()
            assertFalse(isBootstrapHealthy(prefix))
        } finally {
            prefix.deleteRecursively()
        }
    }
}
