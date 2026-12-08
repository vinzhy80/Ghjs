package com.contentstudio.app.runtime

import android.app.ActivityManager
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNotEquals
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
 * while application files remain intact. The second test verifies persisted
 * output and Gallery recovery after a real process restart.
 */
@RunWith(AndroidJUnit4::class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
class DeviceAcceptanceTest {
    private val projectId = "__device_qa_smoke__"
    private val outputName = "final-device-qa-smoke.mp4"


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
    fun test01_bootstrap_ffmpeg_render_and_publish_to_gallery() {
        val context = androidx.test.platform.app.InstrumentationRegistry.getInstrumentation().targetContext
        ActivityScenario.launch(MainActivity::class.java).use {
            val paths = awaitRuntimeReady(context)
            val projectDir = File(paths.homeDir, "ContentStudio/workspaces/$projectId")
            // Remove artifacts from an earlier run so this smoke test cannot pass on stale output.
            assertTrue("Could not reset previous QA workspace", !projectDir.exists() || projectDir.deleteRecursively())
            val proof = File(context.filesDir, "device-qa-restart-proof.txt")
            if (proof.exists()) assertTrue("Could not clear previous restart proof", proof.delete())
            val outputDir = File(projectDir, "output")
            assertTrue("Could not create QA output directory", outputDir.mkdirs() || outputDir.isDirectory)
            File(projectDir, "project.json").writeText("""{"id":"$projectId","title":"Device QA Smoke"}""")

            val output = File(outputDir, outputName)
            val metadata = File(context.cacheDir, "device-qa-ffprobe.txt")
            val command = """
                ffmpeg -hide_banner -loglevel error -y -f lavfi -i color=c=blue:s=320x240:d=1 -an -c:v mpeg4 -pix_fmt yuv420p "${output.absolutePath}" &&
                ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height -of csv=p=0:s=x "${output.absolutePath}" > "${metadata.absolutePath}" &&
                test -s "${metadata.absolutePath}"
            """.trimIndent()
            val exitCode = LinuxRuntimeManager.runInPrefix(context, command)
            assertEquals("FFmpeg encode or FFprobe verification failed", 0, exitCode)
            assertTrue("FFmpeg output is missing or empty", output.isFile && output.length() > 0)
            assertTrue("FFprobe did not report a 320x240 video stream", metadata.readText().contains("320x240"))

            val gallery = runBlocking { StudioRepository.refreshGallery() }
            val galleryState = StudioRepository.galleryRefreshState.value
            assertTrue("Gallery refresh failed: ${galleryState.error}", galleryState.error == null && galleryState.hasLoaded)
            val project = gallery.projects.firstOrNull { it.projectId == projectId }
            assertNotNull("Bridge Gallery did not return the QA project", project)
            assertTrue(
                "Rendered video was not published in Gallery",
                project!!.finished.any { it.name == outputName && it.size > 0 }
            )

            proof.writeText("${targetAppPid(context)}|${output.absolutePath}|${output.length()}")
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
            assertEquals("Restart proof is malformed", 3, fields.size)
            val currentAppPid = targetAppPid(context)
            assertNotEquals(
                "Android Test Orchestrator did not restart the Content Studio app process",
                fields[0].toInt(),
                currentAppPid
            )

            val output = File(fields[1])
            assertTrue("Rendered output did not survive process restart", output.isFile)
            assertEquals("Rendered output size changed after restart", fields[2].toLong(), output.length())

            val gallery = runBlocking { StudioRepository.refreshGallery() }
            val galleryState = StudioRepository.galleryRefreshState.value
            assertTrue("Gallery refresh after restart failed: ${galleryState.error}", galleryState.error == null && galleryState.hasLoaded)
            val project = gallery.projects.firstOrNull { it.projectId == projectId }
            assertNotNull("Gallery could not recover the project after restart", project)
            assertTrue(
                "Gallery did not restore the rendered video after restart",
                project!!.finished.any { it.name == outputName && it.size == output.length() }
            )
        }
    }
}
