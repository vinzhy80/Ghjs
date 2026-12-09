package com.contentstudio.app.runtime

import android.app.ActivityManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.FixMethodOrder
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.MethodSorters
import java.io.File

/**
 * Physical-device acceptance tests.
 *
 * Run with Android Test Orchestrator so each method gets a fresh app process
 * while application files remain intact. The suite validates the actual Bridge
 * render route, final FFprobe metadata, Gallery recovery, app-process restart,
 * and an explicit Bridge-process shutdown/restart.
 */
@RunWith(AndroidJUnit4::class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
class DeviceAcceptanceTest {
    private val projectId = "__device_qa_smoke__"

    private fun targetAppPid(context: android.content.Context): Int {
        val manager = context.getSystemService(android.content.Context.ACTIVITY_SERVICE) as ActivityManager
        return manager.runningAppProcesses
            ?.firstOrNull { it.processName == context.packageName }
            ?.pid
            ?: throw AssertionError("Content Studio app process was not found")
    }

    private fun awaitRuntimeReady(context: android.content.Context) = runBlocking {
        withTimeout(35 * 60 * 1000L) {
            while (!LinuxRuntimeManager.isReady.value) {
                LinuxRuntimeManager.setupError.value?.let {
                    throw AssertionError("Runtime setup failed: $it")
                }
                delay(1_000)
            }
        }
        val paths = BootstrapInstaller.getPaths(context)
        assertTrue("Termux bootstrap was not installed", BootstrapInstaller.isBootstrapInstalled(context))
        assertTrue("Bridge health check failed", LinuxRuntimeManager.refreshHealth() != null)
        paths
    }

    private fun bridgeJson(method: String, path: String, body: String? = null): JSONObject {
        val connection = LinuxRuntimeManager.openBridgeConnection(
            "${LinuxRuntimeManager.BRIDGE_BASE_URL}$path"
        )
        try {
            connection.requestMethod = method
            connection.connectTimeout = 10_000
            connection.readTimeout = 20_000
            if (body != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            }
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val response = stream?.bufferedReader()?.use { it.readText() } ?: "{}"
            assertTrue(
                "Bridge $method $path returned HTTP $code: $response",
                code in 200..299,
            )
            return JSONObject(response)
        } finally {
            connection.disconnect()
        }
    }

    private fun assertPublishedMediaStoreVideo(
        context: android.content.Context,
        uriString: String,
        expectedName: String,
        expectedSize: Long,
    ) {
        assertTrue("MediaStore video acceptance requires Android 10+", Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
        val uri = Uri.parse(uriString)
        val columns = arrayOf(
            MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.SIZE,
            MediaStore.MediaColumns.RELATIVE_PATH,
            MediaStore.MediaColumns.IS_PENDING,
        )
        context.contentResolver.query(uri, columns, null, null, null)?.use { cursor ->
            assertTrue("Exported video is absent from Android MediaStore", cursor.moveToFirst())
            assertEquals(expectedName, cursor.getString(cursor.getColumnIndexOrThrow(MediaStore.MediaColumns.DISPLAY_NAME)))
            assertEquals(expectedSize, cursor.getLong(cursor.getColumnIndexOrThrow(MediaStore.MediaColumns.SIZE)))
            assertEquals(
                "${Environment.DIRECTORY_MOVIES}/ContentStudio/",
                cursor.getString(cursor.getColumnIndexOrThrow(MediaStore.MediaColumns.RELATIVE_PATH)),
            )
            assertEquals(0, cursor.getInt(cursor.getColumnIndexOrThrow(MediaStore.MediaColumns.IS_PENDING)))
        } ?: throw AssertionError("MediaStore returned a null query cursor")

        val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
            ?: throw AssertionError("MediaStore video cannot be opened by a consumer")
        assertEquals("MediaStore video content is truncated", expectedSize, bytes.size.toLong())
    }

    private fun awaitRenderJob(jobId: String): JSONObject = runBlocking {
        withTimeout(10 * 60 * 1000L) {
            while (true) {
                val job = bridgeJson(
                    "GET",
                    "/workspaces/$projectId/render/status",
                )
                assertEquals("Render status changed to another job", jobId, job.optString("id"))
                when (job.optString("status")) {
                    "done" -> return@withTimeout job
                    "error", "interrupted" -> throw AssertionError(
                        "Render job failed: ${job.optString("error", job.optString("step"))}"
                    )
                }
                delay(1_000)
            }
            throw AssertionError("Render did not reach a terminal state")
        }
    }

    @Test
    fun test00_cleartextPolicyAllowsOnlyLocalBridgeLoopback() {
        val policy = android.security.NetworkSecurityPolicy.getInstance()
        assertTrue(
            "Local Bridge HTTP must remain permitted",
            policy.isCleartextTrafficPermitted("127.0.0.1")
        )
        assertTrue(
            "localhost Bridge alias must remain permitted",
            policy.isCleartextTrafficPermitted("localhost")
        )
        assertFalse(
            "External cleartext HTTP must be denied",
            policy.isCleartextTrafficPermitted("example.com")
        )
    }

    @Test
    fun test01_bootstrap_real_render_ffprobe_and_publish_to_gallery() {
        val context = androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().targetContext
        ActivityScenario.launch(MainActivity::class.java).use {
            val paths = awaitRuntimeReady(context)
            val pipTlsCheck = LinuxRuntimeManager.runInPrefix(
                context,
                "python3 -c \"from pip._vendor import certifi; import ssl; ssl.create_default_context(cafile=certifi.where()); print(certifi.where())\"",
            )
            assertEquals(
                "Python pip cannot load the app-private CA bundle",
                0,
                pipTlsCheck,
            )
            assertTrue(
                "Physical-device acceptance target must be ARM64",
                Build.SUPPORTED_ABIS.contains("arm64-v8a"),
            )
            val runtimeEvidence = mutableListOf<String>()
            val runtimeExit = LinuxRuntimeManager.runInPrefix(
                context,
                "set -eu; printf 'uname='; uname -m; printf 'dpkg='; dpkg --print-architecture; printf 'apt='; apt --version | head -n 1",
            ) { runtimeEvidence.add(it.trim()) }
            assertEquals("Termux core package tools failed on device", 0, runtimeExit)
            assertTrue("Termux runtime is not aarch64: $runtimeEvidence", runtimeEvidence.contains("uname=aarch64"))
            assertTrue("dpkg architecture is not aarch64: $runtimeEvidence", runtimeEvidence.contains("dpkg=aarch64"))
            assertTrue("apt did not execute from the installed bootstrap: $runtimeEvidence", runtimeEvidence.any { it.startsWith("apt=apt ") })
            val projectDir = File(paths.homeDir, "ContentStudio/workspaces/$projectId")
            if (projectDir.exists()) {
                StudioRepository.deleteWorkspace(projectId)
                assertFalse("Previous QA workspace could not be removed", projectDir.exists())
            }
            val createdWorkspace = StudioRepository.createWorkspace(projectId)
            assertEquals("Android repository could not create the QA workspace", "ok", createdWorkspace.optString("status"))
            assertEquals(projectId, createdWorkspace.optJSONObject("workspace")?.optString("name"))
            assertTrue("Workspace creation did not create its private directory", projectDir.isDirectory)
            val refreshedWorkspaces = runBlocking { StudioRepository.refreshWorkspaces() }
            assertTrue("Workspace repository did not list the newly created project", refreshedWorkspaces.any { it.name == projectId })
            val assetsDir = File(projectDir, "assets")
            assertTrue("Could not create QA assets directory", assetsDir.mkdirs() || assetsDir.isDirectory)
            val sourceClip = File(assetsDir, "device-source.mp4")
            val sourceProbe = File(context.cacheDir, "device-qa-source-ffprobe.json")
            val sourceCommand = """
                ffmpeg -hide_banner -loglevel error -y -f lavfi -i color=c=blue:s=320x240:d=1.2:r=30 -an -c:v mpeg4 -pix_fmt yuv420p "${sourceClip.absolutePath}" &&
                ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height -of json "${sourceClip.absolutePath}" > "${sourceProbe.absolutePath}" &&
                test -s "${sourceProbe.absolutePath}"
            """.trimIndent()
            assertEquals("Bootstrap FFmpeg/FFprobe smoke command failed", 0, LinuxRuntimeManager.runInPrefix(context, sourceCommand))
            assertTrue("Source clip is missing or empty", sourceClip.isFile && sourceClip.length() > 0)
            val sourceMetadata = JSONObject(sourceProbe.readText())
            val sourceStream = sourceMetadata.getJSONArray("streams").getJSONObject(0)
            assertEquals("mpeg4", sourceStream.optString("codec_name"))
            assertEquals(320, sourceStream.optInt("width"))
            assertEquals(240, sourceStream.optInt("height"))

            File(projectDir, "project.json").writeText(
                """{"id":"$projectId","name":"$projectId","title":"Device QA Smoke","aspect_ratio":"16:9","scenes":[{"id":"device-scene-1","duration":1.2,"visual":"assets/device-source.mp4","narration":"Device acceptance smoke"}],"audio":{"vo_file":null,"bgm_file":null,"bgm_volume":0.18},"output_file":null}"""
            )

            val start = bridgeJson(
                "POST",
                "/workspaces/$projectId/render",
                """{"aspect_ratio":"16:9","resolution":"720p"}""",
            )
            assertEquals("ok", start.optString("status"))
            val jobId = start.optString("job_id")
            assertTrue("Bridge did not return a render job identity", jobId.startsWith("render_"))

            val job = awaitRenderJob(jobId)
            assertEquals("done", job.optString("status"))
            val validation = job.optJSONObject("output_validation")
                ?: throw AssertionError("Render did not persist final FFprobe validation")
            assertTrue("Final video codec is missing", validation.optString("video_codec").isNotBlank())
            assertTrue("Final audio codec is missing", validation.optString("audio_codec").isNotBlank())
            assertEquals(1280, validation.optInt("width"))
            assertEquals(720, validation.optInt("height"))
            assertTrue("Final render duration is invalid", validation.optDouble("duration") > 0.0)

            val relativeOutput = job.optString("output_file")
            assertTrue(
                "Final output was not published under renders/",
                relativeOutput.startsWith("renders/") && !relativeOutput.contains("..")
            )
            val output = File(projectDir, relativeOutput)
            assertTrue("Rendered video is missing or empty", output.isFile && output.length() > 0)
            assertEquals("Bridge output size does not match the published file", output.length(), job.optLong("size"))

            val playbackUri = FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                output,
            )
            val playbackBytes = context.contentResolver.openInputStream(playbackUri)?.use {
                it.readBytes().size.toLong()
            } ?: throw AssertionError("Gallery playback URI cannot open the rendered video")
            assertEquals("Gallery playback stream is truncated", output.length(), playbackBytes)

            val gallery = runBlocking { StudioRepository.refreshGallery() }
            val galleryState = StudioRepository.galleryRefreshState.value
            assertTrue("Gallery refresh failed: ${galleryState.error}", galleryState.error == null && galleryState.hasLoaded)
            val project = gallery.projects.firstOrNull { it.projectId == projectId }
            assertNotNull("Bridge Gallery did not return the QA project", project)
            val outputName = output.name
            assertTrue(
                "Rendered video was not published in Gallery",
                project!!.finished.any { it.name == outputName && it.size == output.length() }
            )

            val mediaStoreUri = LinuxRuntimeManager.exportVideoToGallery(context, output).getOrThrow()
            assertPublishedMediaStoreVideo(context, mediaStoreUri, output.name, output.length())

            val galleryItem = project!!.finished.first { it.name == output.name && it.size == output.length() }
            assertTrue("Bridge Gallery returned no deletable media path", galleryItem.path.isNotBlank())
            val proof = File(context.filesDir, "device-qa-restart-proof.txt")
            if (proof.exists()) assertTrue("Could not clear previous restart proof", proof.delete())
            proof.writeText("${targetAppPid(context)}|${output.absolutePath}|${output.length()}|$jobId|$mediaStoreUri|${galleryItem.path}")
        }
    }

    @Test
    fun test02_gallery_and_rendered_file_survive_app_process_restart() {
        val context = androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().targetContext
        ActivityScenario.launch(MainActivity::class.java).use {
            awaitRuntimeReady(context)
            val proof = File(context.filesDir, "device-qa-restart-proof.txt")
            assertTrue("First test did not persist its restart proof", proof.isFile)
            val fields = proof.readText().split("|")
            assertEquals("Restart proof is malformed", 6, fields.size)
            val currentAppPid = targetAppPid(context)
            assertNotEquals(
                "Android Test Orchestrator did not restart the Content Studio app process",
                fields[0].toInt(),
                currentAppPid
            )

            val output = File(fields[1])
            assertTrue("Rendered output did not survive app process restart", output.isFile)
            assertEquals("Rendered output size changed after restart", fields[2].toLong(), output.length())

            val gallery = runBlocking { StudioRepository.refreshGallery() }
            val galleryState = StudioRepository.galleryRefreshState.value
            assertTrue("Gallery refresh after app restart failed: ${galleryState.error}", galleryState.error == null && galleryState.hasLoaded)
            val project = gallery.projects.firstOrNull { it.projectId == projectId }
            assertNotNull("Gallery could not recover the project after app restart", project)
            assertTrue(
                "Gallery did not restore the rendered video after app restart",
                project!!.finished.any { it.name == output.name && it.size == output.length() }
            )

            assertPublishedMediaStoreVideo(context, fields[4], output.name, output.length())
        }
    }

    @Test
    fun test03_bridge_process_restart_recovers_persisted_gallery_output() {
        val context = androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().targetContext
        ActivityScenario.launch(MainActivity::class.java).use {
            awaitRuntimeReady(context)
            val proof = File(context.filesDir, "device-qa-restart-proof.txt")
            assertTrue("Render proof is missing before Bridge restart", proof.isFile)
            val fields = proof.readText().split("|")
            assertEquals("Restart proof is malformed", 6, fields.size)
            val output = File(fields[1])
            assertTrue("Rendered output is missing before Bridge restart", output.isFile)

            assertEquals("Bridge was not healthy before restart", "ok", LinuxRuntimeManager.refreshHealth()?.optString("status"))
            assertTrue("Bridge process did not stop cleanly", LinuxRuntimeManager.shutdownServerCleanly())
            assertNull("Bridge health remained available after confirmed shutdown", LinuxRuntimeManager.refreshHealth())
            assertTrue("Bridge failed to start after explicit process restart", LinuxRuntimeManager.ensureServerRunning(context))
            assertEquals("Bridge health did not recover after restart", "ok", LinuxRuntimeManager.refreshHealth()?.optString("status"))

            val gallery = runBlocking { StudioRepository.refreshGallery() }
            val galleryState = StudioRepository.galleryRefreshState.value
            assertTrue("Gallery refresh after Bridge restart failed: ${galleryState.error}", galleryState.error == null && galleryState.hasLoaded)
            val project = gallery.projects.firstOrNull { it.projectId == projectId }
            assertNotNull("Gallery could not recover project after Bridge restart", project)
            assertTrue(
                "Gallery did not restore output after Bridge restart",
                project!!.finished.any { it.name == output.name && it.size == output.length() }
            )

            assertPublishedMediaStoreVideo(context, fields[4], output.name, output.length())
            assertTrue(
                "Bridge Gallery delete endpoint rejected the QA output",
                runBlocking { LinuxRuntimeManager.deleteMediaFiles(listOf(fields[5])) },
            )
            val afterDelete = runBlocking { StudioRepository.refreshGallery() }
            val deletedProject = afterDelete.projects.firstOrNull { it.projectId == projectId }
            assertTrue(
                "Deleted render is still visible in Bridge Gallery",
                deletedProject?.finished?.none { it.name == output.name } != false,
            )
            val removed = context.contentResolver.delete(Uri.parse(fields[4]), null, null)
            assertEquals("MediaStore QA artifact could not be cleaned up", 1, removed)
        }
    }
}
