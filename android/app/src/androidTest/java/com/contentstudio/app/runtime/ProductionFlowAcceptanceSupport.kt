package com.contentstudio.app.runtime

import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import java.io.File
import java.io.InputStream

/** Shared assertions for a real Chat -> CLI -> asset -> TTS -> render acceptance flow. */
internal object ProductionFlowAcceptanceSupport {
    private fun countStreamBytes(input: InputStream): Long {
        val buffer = ByteArray(64 * 1024)
        var total = 0L
        while (true) {
            val count = input.read(buffer)
            if (count < 0) return total
            total += count.toLong()
        }
    }

    fun awaitCompletedRenderJob(
        workspace: String,
        expectedJobId: String? = null,
        timeoutMs: Long = 15 * 60 * 1000L,
    ): JSONObject = runBlocking {
        withTimeout(timeoutMs) {
            while (true) {
                val response = StudioApiClient.getBlocking(
                    "/workspaces/$workspace/render/status",
                    timeoutMs = 30_000,
                )
                assertTrue("Bridge render status request failed: ${response.error}", response.isOk)
                val job = response.body
                val jobId = job.optString("id")
                assertTrue("Bridge did not expose a render job ID", jobId.startsWith("render_"))
                if (expectedJobId != null) {
                    assertEquals("Bridge returned another render job", expectedJobId, jobId)
                }
                when (job.optString("status")) {
                    "done" -> return@withTimeout job
                    "error", "interrupted", "cancelled" -> throw AssertionError(
                        "Integrated render failed: ${job.optString("error", job.optString("step"))}",
                    )
                }
                delay(1_000)
            }
            throw AssertionError("Render did not reach a terminal state")
        }
    }

    fun assertRenderedOutputGalleryAndMediaStore(
        context: Context,
        workspace: String,
        completedJob: JSONObject,
    ): String {
        assertEquals("Bridge render did not complete", "done", completedJob.optString("status"))
        val validation = completedJob.optJSONObject("output_validation")
            ?: throw AssertionError("Render did not persist FFprobe output validation")
        assertTrue("Rendered video codec is missing", validation.optString("video_codec").isNotBlank())
        assertTrue("Rendered audio codec is missing", validation.optString("audio_codec").isNotBlank())
        assertTrue("Rendered width is invalid", validation.optInt("width") > 0)
        assertTrue("Rendered height is invalid", validation.optInt("height") > 0)
        assertTrue("Rendered duration is invalid", validation.optDouble("duration") > 0.0)

        val relativeOutput = completedJob.optString("output_file")
        assertTrue(
            "Render output is not published beneath renders/",
            relativeOutput.startsWith("renders/") && !relativeOutput.contains(".."),
        )
        val paths = BootstrapInstaller.getPaths(context)
        val workspaceDir = File(paths.homeDir, "ContentStudio/workspaces/$workspace")
        val output = File(workspaceDir, relativeOutput)
        assertTrue("Rendered output is missing or empty", output.isFile && output.length() > 0L)
        assertEquals("Bridge output size differs from the final file", output.length(), completedJob.optLong("size"))

        val playbackUri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            output,
        )
        val playbackBytes = context.contentResolver.openInputStream(playbackUri)?.use {
            countStreamBytes(it)
        } ?: throw AssertionError("Gallery playback URI cannot open the final render")
        assertEquals("Final render playback stream is truncated", output.length(), playbackBytes)

        val gallery = runBlocking { StudioRepository.refreshGallery() }
        val galleryState = StudioRepository.galleryRefreshState.value
        assertTrue("Gallery refresh failed: ${galleryState.error}", galleryState.error == null && galleryState.hasLoaded)
        val galleryProject = gallery.projects.firstOrNull { it.projectId == workspace }
        assertNotNull("Rendered project is absent from Bridge Gallery", galleryProject)
        assertTrue(
            "Final render is absent from Gallery",
            galleryProject!!.finished.any { it.name == output.name && it.size == output.length() },
        )

        val mediaStoreUri = LinuxRuntimeManager.exportVideoToGallery(context, output).getOrThrow()
        assertPublishedMediaStoreVideo(context, mediaStoreUri, output.name, output.length())
        return mediaStoreUri
    }

    fun cancelActiveRenderForCleanup(workspace: String) {
        runBlocking {
            val status = StudioApiClient.getBlocking(
                "/workspaces/$workspace/render/status",
                timeoutMs = 30_000,
            )
            if (!status.isOk || status.optString("status") != "running") return@runBlocking

            val cancelled = StudioApiClient.postBlocking(
                "/workspaces/$workspace/render/cancel",
                JSONObject(),
                timeoutMs = 30_000,
            )
            assertTrue("Bridge refused QA render cancellation: ${cancelled.error}", cancelled.isOk)
            withTimeout(120_000L) {
                while (true) {
                    val current = StudioApiClient.getBlocking(
                        "/workspaces/$workspace/render/status",
                        timeoutMs = 30_000,
                    )
                    if (current.isOk && current.optString("status") != "running") return@withTimeout
                    delay(500)
                }
            }
        }
    }

    fun deleteMediaStoreExport(context: Context, uriString: String?) {
        if (!uriString.isNullOrBlank()) {
            context.contentResolver.delete(Uri.parse(uriString), null, null)
        }
    }

    private fun assertPublishedMediaStoreVideo(
        context: Context,
        uriString: String,
        expectedName: String,
        expectedSize: Long,
    ) {
        assertTrue("MediaStore export requires Android 10+", Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
        val uri = Uri.parse(uriString)
        val columns = arrayOf(
            MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.SIZE,
            MediaStore.MediaColumns.RELATIVE_PATH,
            MediaStore.MediaColumns.IS_PENDING,
        )
        val cursor = context.contentResolver.query(uri, columns, null, null, null)
            ?: throw AssertionError("MediaStore returned a null query cursor")
        cursor.use {
            assertTrue("Final video is absent from MediaStore", it.moveToFirst())
            assertEquals(expectedName, it.getString(it.getColumnIndexOrThrow(MediaStore.MediaColumns.DISPLAY_NAME)))
            assertEquals(expectedSize, it.getLong(it.getColumnIndexOrThrow(MediaStore.MediaColumns.SIZE)))
            assertEquals(
                "${Environment.DIRECTORY_MOVIES}/ContentStudio/",
                it.getString(it.getColumnIndexOrThrow(MediaStore.MediaColumns.RELATIVE_PATH)),
            )
            assertEquals(0, it.getInt(it.getColumnIndexOrThrow(MediaStore.MediaColumns.IS_PENDING)))
        }
        val streamedSize = context.contentResolver.openInputStream(uri)?.use { countStreamBytes(it) }
            ?: throw AssertionError("MediaStore video cannot be opened")
        assertEquals("MediaStore video is truncated", expectedSize, streamedSize)
    }
}
