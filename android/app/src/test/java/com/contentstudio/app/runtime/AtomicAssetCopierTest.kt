package com.contentstudio.app.runtime

import java.io.ByteArrayInputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.nio.charset.StandardCharsets
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AtomicAssetCopierTest {
    @Test
    fun successfulCopyReplacesLastGoodAssetAndLeavesNoTemporaryFile() {
        val directory = createTempDirectory()
        try {
            val target = File(directory, "studio-bridge.js")
            target.writeText("last-good")
            AtomicAssetCopier.copy(
                ByteArrayInputStream("new-complete-asset".toByteArray(StandardCharsets.UTF_8)),
                target,
            )

            assertEquals("new-complete-asset", target.readText())
            assertNoTemporaryAssets(directory, target.name)
        } finally {
            directory.deleteRecursively()
        }
    }

    @Test
    fun failedPublicationPreservesLastGoodAssetAndCleansTemporaryFile() {
        val directory = createTempDirectory()
        try {
            val target = File(directory, "bridge-auth.js")
            target.writeText("last-good")

            assertIoFailure {
                AtomicAssetCopier.copy(
                    ByteArrayInputStream("new-asset".toByteArray(StandardCharsets.UTF_8)),
                    target,
                ) { _, _ -> false }
            }

            assertEquals("last-good", target.readText())
            assertNoTemporaryAssets(directory, target.name)
        } finally {
            directory.deleteRecursively()
        }
    }

    @Test
    fun emptyPackagedAssetIsRejectedWithoutReplacingLastGoodFile() {
        val directory = createTempDirectory()
        try {
            val target = File(directory, "media-path.js")
            target.writeText("last-good")

            assertIoFailure {
                AtomicAssetCopier.copy(ByteArrayInputStream(ByteArray(0)), target)
            }

            assertEquals("last-good", target.readText())
            assertNoTemporaryAssets(directory, target.name)
        } finally {
            directory.deleteRecursively()
        }
    }

    @Test
    fun assetStreamFailurePreservesLastGoodFileAndCleansTemporaryFile() {
        val directory = createTempDirectory()
        try {
            val target = File(directory, "render-job-store.js")
            target.writeText("last-good")
            val brokenStream = object : InputStream() {
                override fun read(): Int = throw IOException("simulated asset read failure")
            }

            assertIoFailure {
                AtomicAssetCopier.copy(brokenStream, target)
            }

            assertEquals("last-good", target.readText())
            assertNoTemporaryAssets(directory, target.name)
        } finally {
            directory.deleteRecursively()
        }
    }

    private fun createTempDirectory(): File =
        File.createTempFile("atomic-assets-", ".dir").apply {
            delete()
            mkdirs()
        }

    private fun assertNoTemporaryAssets(directory: File, assetName: String) {
        val prefix = ".$assetName."
        assertFalse(directory.listFiles().orEmpty().any { it.name.startsWith(prefix) })
    }

    private fun assertIoFailure(action: () -> Unit) {
        var failed = false
        try {
            action()
        } catch (_: IOException) {
            failed = true
        }
        assertTrue("Expected IOException", failed)
    }
}
