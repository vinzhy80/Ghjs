package com.contentstudio.app.runtime

import android.Manifest
import android.content.Context
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.rule.GrantPermissionRule
import androidx.test.platform.app.InstrumentationRegistry
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/**
 * Live Android acceptance for yt-dlp and stock-media acquisition:
 * install/update, YouTube metadata extraction, actual media download,
 * Wikimedia-backed stock fetch, then Bridge Gallery indexing.
 */
@RunWith(AndroidJUnit4::class)
class MediaAcquisitionAcceptanceTest {
    @get:Rule
    val notificationPermission = GrantPermissionRule.grant(Manifest.permission.POST_NOTIFICATIONS)


    private data class ShellResult(val exitCode: Int, val output: String)

    private fun runInRuntime(context: Context, command: String): ShellResult {
        val output = StringBuilder()
        val exitCode = LinuxRuntimeManager.runInPrefix(context, command) { line ->
            output.append(line).append('\n')
        }
        return ShellResult(exitCode, output.toString())
    }

    private fun resolveStudioPath(studioRoot: File, rawPath: String): File {
        require(rawPath.isNotBlank()) { "Path media dari engine kosong" }
        val reported = File(rawPath)
        return (if (reported.isAbsolute) reported else File(studioRoot, rawPath)).canonicalFile
    }

    private fun awaitRuntimeReady() {
        runBlocking {
            withTimeout(35 * 60 * 1000L) {
                while (!LinuxRuntimeManager.isReady.value) {
                    LinuxRuntimeManager.setupError.value?.let {
                        throw AssertionError("Runtime setup failed: ${it}")
                    }
                    delay(1_000)
                }
            }
        }
    }

    private fun bridgeHealthCheck() {
        assertNotNull("Bridge health check failed", LinuxRuntimeManager.refreshHealth())
    }

    @Test
    fun liveYtDlpAndStockScraperAssetsAreVisibleInGallery() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        ActivityScenario.launch(MainActivity::class.java).use {
            awaitRuntimeReady()
            bridgeHealthCheck()

            val paths = BootstrapInstaller.getPaths(context)
            val importIsolation = runInRuntime(
                context,
                "cd \"" + paths.homeDir + "/ContentStudio\" && python3 -c 'import sys; import engine.media_fetcher; from engine.egress_proxy import PublicEgressProxy; print(\"SSL_MODULE_LOADED=\" + str(\"ssl\" in sys.modules)); print(\"ENGINE_FETCH_MODULE_LOADED=\" + str(\"engine.fetch\" in sys.modules))'",
            )
            assertTrue(
                "yt-dlp parent must not load Python ssl/libcrypto: exit=" + importIsolation.exitCode + "; output=" + importIsolation.output,
                importIsolation.exitCode == 0 &&
                    importIsolation.output.contains("SSL_MODULE_LOADED=False") &&
                    importIsolation.output.contains("ENGINE_FETCH_MODULE_LOADED=False"),
            )
            val studioRoot = File(paths.homeDir, "ContentStudio")
            val projectId = "qa_media_acquisition_${System.currentTimeMillis()}"
            val workspace = File(studioRoot, "workspaces/$projectId")
            val assetsDir = File(workspace, "assets")
            assertTrue("Cannot create isolated QA workspace", assetsDir.mkdirs() || assetsDir.isDirectory)
            File(workspace, "audio").mkdirs()
            File(workspace, "project.json").writeText(
                JSONObject()
                    .put("name", projectId)
                    .put("title", "Media Acquisition QA")
                    .put("aspect_ratio", "16:9")
                    .toString(),
                Charsets.UTF_8,
            )

            val failures = mutableListOf<String>()
            val environmentSkips = mutableListOf<String>()
            var ytDlpReady = false
            var youtubeVideoId: String? = null
            var downloadedProjectName: String? = null
            var downloadedLibraryPath: String? = null
            var scrapedAssetName: String? = null

            val update = runInRuntime(
                context,
                """cd "${'$'}HOME/ContentStudio" &&
                   python3 engine/media_fetcher.py update-ytdlp &&
                   "${'$'}HOME/.cache/bin/yt-dlp" --version""".trimIndent(),
            )
            val version = Regex("""\d{4}\.\d{2}\.\d{2}(?:\.\d+)?""")
                .findAll(update.output)
                .lastOrNull()
                ?.value
            if (update.exitCode == 0 && version != null) {
                ytDlpReady = true
            } else {
                failures += "yt-dlp install/version failed (exit=${update.exitCode}): ${update.output.takeLast(1200)}"
            }

            if (ytDlpReady) {
                // Report only whether a valid app-private cookie jar exists.
                // Never expose cookie values or the private cookie path in logs.
                val cookieProbe = runInRuntime(
                    context,
                    """cd "${'$'}HOME/ContentStudio" &&
                       python3 -c 'from engine.media_fetcher import _ytdlp_cookie_args; print("YTDLP_COOKIES_AVAILABLE=" + ("yes" if _ytdlp_cookie_args() else "no"))'""".trimIndent(),
                )
                val youtubeCookiesAvailable =
                    cookieProbe.exitCode == 0 &&
                        cookieProbe.output.contains("YTDLP_COOKIES_AVAILABLE=yes")
                if (cookieProbe.exitCode != 0) {
                    failures += "Could not inspect app-private YouTube cookie status (exit=${cookieProbe.exitCode}): ${cookieProbe.output.takeLast(500)}"
                }

                val searchJson = File(paths.tmpDir, "media-search-$projectId.json")
                searchJson.parentFile?.mkdirs()
                searchJson.delete()
                val search = runInRuntime(
                    context,
                    """cd "${'$'}HOME/ContentStudio" &&
                       python3 engine/media_fetcher.py search --query 'Sintel trailer Blender Foundation' --source ytdlp --type video --limit 1 > "${searchJson.absolutePath}"""".trimIndent(),
                )
                try {
                    assertTrue("yt-dlp YouTube search command failed (exit=${search.exitCode}): ${search.output}", search.exitCode == 0)
                    assertTrue("yt-dlp search returned no JSON output", searchJson.isFile)
                    val results = JSONArray(searchJson.readText(Charsets.UTF_8))
                    assertTrue("yt-dlp YouTube extractor returned no results", results.length() > 0)
                    val first = results.getJSONObject(0)
                    val videoId = first.optString("id")
                    assertTrue("yt-dlp result has no video ID", videoId.isNotBlank())
                    assertTrue(
                        "yt-dlp result did not contain a valid 11-character YouTube video ID",
                        Regex("^[A-Za-z0-9_-]{11}$").matches(videoId),
                    )
                    assertTrue("yt-dlp result has no title", first.optString("title").isNotBlank())
                    assertTrue("yt-dlp returned the wrong source", first.optString("provider") == "yt-dlp")
                    youtubeVideoId = videoId
                } catch (error: Throwable) {
                    val detail = search.output + "\n" + (error.message ?: "")
                    if (isRecoverableYtDlpBotChallenge(search.exitCode, detail)) {
                        val cookieContext = when {
                            cookieProbe.exitCode != 0 ->
                                "The app-private cookie status could not be verified."
                            youtubeCookiesAvailable ->
                                "App-private YouTube cookies were detected, but the current network egress was still challenged."
                            else ->
                                "No app-private YouTube cookies are configured. Import a Netscape cookies.txt through Settings → Akses YouTube (opsional) before retrying on the physical device."
                        }
                        val message = "YouTube search was not verified: $cookieContext The current network returned a YouTube bot/sign-in challenge (exit=${search.exitCode}); this is not a successful search."
                        environmentSkips += message
                        System.err.println("[NOT-VERIFIED] $message")
                    } else {
                        failures += "yt-dlp YouTube search/extraction failed (exit=${search.exitCode}): ${error.message ?: error.javaClass.simpleName}; output=${search.output.takeLast(800)}"
                    }
                } finally {
                    searchJson.delete()
                }

                val videoId = youtubeVideoId
                if (videoId.isNullOrBlank()) {
                    failures += "YouTube download was not run because yt-dlp did not produce a verified video ID"
                } else {
                    val youtubeUrl = "https://www.youtube.com/watch?v=$videoId"
                    val downloadJson = File(paths.tmpDir, "media-download-$projectId.json")
                    downloadJson.delete()
                    val download = runInRuntime(
                        context,
                        """cd "${'$'}HOME/ContentStudio" &&
                           python3 engine/media_fetcher.py download --url '$youtubeUrl' --project '$projectId' > "${downloadJson.absolutePath}"""".trimIndent(),
                    )
                    try {
                        assertTrue("yt-dlp real YouTube download failed (exit=${download.exitCode}): ${download.output}", download.exitCode == 0)
                        assertTrue("yt-dlp download returned no result JSON", downloadJson.isFile)
                        val result = JSONObject(downloadJson.readText(Charsets.UTF_8))
                        assertTrue("yt-dlp did not return status=ok: $result", result.optString("status") == "ok")
                        val qa = result.optJSONObject("qa")
                        assertNotNull("Downloaded media has no FFprobe QA result", qa)
                        assertTrue("Downloaded media failed FFprobe QA: $qa", qa!!.optBoolean("passed"))
                        val projectPath = result.optString("projectFile")
                        assertTrue("yt-dlp result has no projectFile path", projectPath.isNotBlank())
                        val projectFile = resolveStudioPath(studioRoot, projectPath)
                        assertTrue(
                            "Downloaded media was not copied into the expected project assets folder " +
                                "(reported=$projectPath, resolved=${projectFile.absolutePath}, " +
                                "exists=${projectFile.isFile}, bytes=${projectFile.length()}, " +
                                "expected=${assetsDir.canonicalPath})",
                            projectFile.isFile && projectFile.length() > 0L &&
                                projectFile.parentFile?.canonicalFile == assetsDir.canonicalFile,
                        )
                        downloadedProjectName = projectFile.name

                        val libraryPath = result.optString("file")
                        if (libraryPath.isNotBlank()) downloadedLibraryPath = libraryPath
                        val libraryFile = resolveStudioPath(studioRoot, libraryPath)
                        val expectedLibraryDir = File(studioRoot, "library/media").canonicalFile
                        assertTrue(
                            "Downloaded media was not retained in the media library " +
                                "(reported=$libraryPath, resolved=${libraryFile.absolutePath}, " +
                                "exists=${libraryFile.isFile}, bytes=${libraryFile.length()})",
                            libraryFile.isFile && libraryFile.length() > 0L &&
                                libraryFile.parentFile?.canonicalFile == expectedLibraryDir,
                        )
                    } catch (error: Throwable) {
                        failures += "yt-dlp real YouTube download/QA/project-copy failed: ${error.message ?: error.javaClass.simpleName}"
                    } finally {
                        downloadJson.delete()
                    }
                }
            } else {
                failures += "YouTube search and yt-dlp download were not run because binary installation failed"
            }

            val stockOut = "workspaces/$projectId/assets/stock-scrape-qa.jpg"
            val stockJson = File(paths.tmpDir, "stock-scrape-$projectId.json")
            stockJson.delete()
            val stock = runInRuntime(
                context,
                """cd "${'$'}HOME/ContentStudio" &&
                   python3 engine/assets/stock_worker.py --project '$projectId' --out '$stockOut' --query 'nature landscape' --aspect-ratio '16:9' > "${stockJson.absolutePath}"""".trimIndent(),
            )
            try {
                assertTrue("Stock scraper command failed (exit=${stock.exitCode}): ${stock.output}", stock.exitCode == 0)
                assertTrue("Stock scraper returned no result JSON", stockJson.isFile)
                val result = JSONObject(stockJson.readText(Charsets.UTF_8))
                assertTrue("Stock scraper did not return status=ok: $result", result.optString("status") == "ok")
                assertTrue("Stock scraper has no source provider", result.optString("provider").isNotBlank())
                val asset = File(studioRoot, result.optString("file"))
                assertTrue("Scraped stock asset is missing or empty", asset.isFile && asset.length() > 0)
                scrapedAssetName = asset.name
            } catch (error: Throwable) {
                failures += "Wikimedia/Pexels/Pixabay stock scraping/download failed: ${error.message ?: error.javaClass.simpleName}"
            } finally {
                stockJson.delete()
            }

            try {
                val tree = runBlocking { StudioRepository.refreshGallery() }
                val state = StudioRepository.galleryRefreshState.value
                assertTrue("Gallery refresh returned an error: ${state.error}", state.error == null && state.hasLoaded)
                val project = tree.projects.firstOrNull { it.projectId == projectId }
                assertNotNull("Gallery did not index the QA workspace", project)
                val rawNames = project!!.raw.map { it.name }.toSet()
                downloadedProjectName?.let {
                    assertTrue("Gallery is missing the yt-dlp downloaded video $it", it in rawNames)
                }
                scrapedAssetName?.let {
                    assertTrue("Gallery is missing the scraped stock image $it", it in rawNames)
                }
                assertTrue(
                    "Gallery contains neither the yt-dlp nor stock-scraper result",
                    downloadedProjectName != null || scrapedAssetName != null,
                )
            } catch (error: Throwable) {
                failures += "Bridge Gallery indexing/refresh failed: ${error.message ?: error.javaClass.simpleName}"
            } finally {
                // Remove only this test's library artifact and workspace; preserve installed yt-dlp.
                downloadedLibraryPath?.let { relative ->
                    val libraryRoot = File(studioRoot, "library/media").canonicalFile
                    val candidate = resolveStudioPath(studioRoot, relative)
                    if (candidate.parentFile == libraryRoot) candidate.delete()
                }
                workspace.deleteRecursively()
            }

            if (environmentSkips.isNotEmpty()) {
                System.err.println("[ACCEPTANCE] Checks not verified: ${environmentSkips.joinToString(" | ")}")
            }
            assertTrue(
                "Android media-acquisition acceptance is incomplete. Failures:\n" +
                    failures.joinToString("\n") +
                    "\nChecks not verified:\n" +
                    environmentSkips.joinToString("\n"),
                failures.isEmpty() && environmentSkips.isEmpty(),
            )
        }
    }
}
}HOME/ContentStudio" &&
                       python3 -c 'from engine.media_fetcher import _ytdlp_cookie_args; print("YTDLP_COOKIES_AVAILABLE=" + ("yes" if _ytdlp_cookie_args() else "no"))'""".trimIndent(),
                )
                val youtubeCookiesAvailable =
                    cookieProbe.exitCode == 0 &&
                        cookieProbe.output.contains("YTDLP_COOKIES_AVAILABLE=yes")
                if (cookieProbe.exitCode != 0) {
                    failures += "Could not inspect app-private YouTube cookie status (exit=${cookieProbe.exitCode}): ${cookieProbe.output.takeLast(500)}"
                }

                val searchJson = File(paths.tmpDir, "media-search-$projectId.json")
                searchJson.parentFile?.mkdirs()
                searchJson.delete()
                val search = runInRuntime(
                    context,
                    """cd "${'$'}HOME/ContentStudio" &&
                       python3 engine/media_fetcher.py search --query 'Sintel trailer Blender Foundation' --source ytdlp --type video --limit 1 > "${searchJson.absolutePath}"""".trimIndent(),
                )
                try {
                    assertTrue("yt-dlp YouTube search command failed (exit=${search.exitCode}): ${search.output}", search.exitCode == 0)
                    assertTrue("yt-dlp search returned no JSON output", searchJson.isFile)
                    val results = JSONArray(searchJson.readText(Charsets.UTF_8))
                    assertTrue("yt-dlp YouTube extractor returned no results", results.length() > 0)
                    val first = results.getJSONObject(0)
                    val videoId = first.optString("id")
                    assertTrue("yt-dlp result has no video ID", videoId.isNotBlank())
                    assertTrue(
                        "yt-dlp result did not contain a valid 11-character YouTube video ID",
                        Regex("^[A-Za-z0-9_-]{11}$").matches(videoId),
                    )
                    assertTrue("yt-dlp result has no title", first.optString("title").isNotBlank())
                    assertTrue("yt-dlp returned the wrong source", first.optString("provider") == "yt-dlp")
                    youtubeVideoId = videoId
                } catch (error: Throwable) {
                    val detail = search.output + "\n" + (error.message ?: "")
                    if (isRecoverableYtDlpBotChallenge(search.exitCode, detail)) {
                        val message = "YouTube search could not be verified: the public CI egress was challenged by YouTube bot protection (exit=${search.exitCode}). This is an upstream access restriction, not a successful search."
                        environmentSkips += message
                        System.err.println("[NOT-VERIFIED] $message")
                    } else {
                        failures += "yt-dlp YouTube search/extraction failed (exit=${search.exitCode}): ${error.message ?: error.javaClass.simpleName}; output=${search.output.takeLast(800)}"
                    }
                } finally {
                    searchJson.delete()
                }

                val videoId = youtubeVideoId
                if (videoId.isNullOrBlank()) {
                    failures += "YouTube download was not run because yt-dlp did not produce a verified video ID"
                } else {
                    val youtubeUrl = "https://www.youtube.com/watch?v=$videoId"
                    val downloadJson = File(paths.tmpDir, "media-download-$projectId.json")
                    downloadJson.delete()
                    val download = runInRuntime(
                        context,
                        """cd "${'$'}HOME/ContentStudio" &&
                           python3 engine/media_fetcher.py download --url '$youtubeUrl' --project '$projectId' > "${downloadJson.absolutePath}"""".trimIndent(),
                    )
                    try {
                        assertTrue("yt-dlp real YouTube download failed (exit=${download.exitCode}): ${download.output}", download.exitCode == 0)
                        assertTrue("yt-dlp download returned no result JSON", downloadJson.isFile)
                        val result = JSONObject(downloadJson.readText(Charsets.UTF_8))
                        assertTrue("yt-dlp did not return status=ok: $result", result.optString("status") == "ok")
                        val qa = result.optJSONObject("qa")
                        assertNotNull("Downloaded media has no FFprobe QA result", qa)
                        assertTrue("Downloaded media failed FFprobe QA: $qa", qa!!.optBoolean("passed"))
                        val projectPath = result.optString("projectFile")
                        assertTrue("yt-dlp result has no projectFile path", projectPath.isNotBlank())
                        val projectFile = resolveStudioPath(studioRoot, projectPath)
                        assertTrue(
                            "Downloaded media was not copied into the expected project assets folder " +
                                "(reported=$projectPath, resolved=${projectFile.absolutePath}, " +
                                "exists=${projectFile.isFile}, bytes=${projectFile.length()}, " +
                                "expected=${assetsDir.canonicalPath})",
                            projectFile.isFile && projectFile.length() > 0L &&
                                projectFile.parentFile?.canonicalFile == assetsDir.canonicalFile,
                        )
                        downloadedProjectName = projectFile.name

                        val libraryPath = result.optString("file")
                        if (libraryPath.isNotBlank()) downloadedLibraryPath = libraryPath
                        val libraryFile = resolveStudioPath(studioRoot, libraryPath)
                        val expectedLibraryDir = File(studioRoot, "library/media").canonicalFile
                        assertTrue(
                            "Downloaded media was not retained in the media library " +
                                "(reported=$libraryPath, resolved=${libraryFile.absolutePath}, " +
                                "exists=${libraryFile.isFile}, bytes=${libraryFile.length()})",
                            libraryFile.isFile && libraryFile.length() > 0L &&
                                libraryFile.parentFile?.canonicalFile == expectedLibraryDir,
                        )
                    } catch (error: Throwable) {
                        failures += "yt-dlp real YouTube download/QA/project-copy failed: ${error.message ?: error.javaClass.simpleName}"
                    } finally {
                        downloadJson.delete()
                    }
                }
            } else {
                failures += "YouTube search and yt-dlp download were not run because binary installation failed"
            }

            val stockOut = "workspaces/$projectId/assets/stock-scrape-qa.jpg"
            val stockJson = File(paths.tmpDir, "stock-scrape-$projectId.json")
            stockJson.delete()
            val stock = runInRuntime(
                context,
                """cd "${'$'}HOME/ContentStudio" &&
                   python3 engine/assets/stock_worker.py --project '$projectId' --out '$stockOut' --query 'nature landscape' --aspect-ratio '16:9' > "${stockJson.absolutePath}"""".trimIndent(),
            )
            try {
                assertTrue("Stock scraper command failed (exit=${stock.exitCode}): ${stock.output}", stock.exitCode == 0)
                assertTrue("Stock scraper returned no result JSON", stockJson.isFile)
                val result = JSONObject(stockJson.readText(Charsets.UTF_8))
                assertTrue("Stock scraper did not return status=ok: $result", result.optString("status") == "ok")
                assertTrue("Stock scraper has no source provider", result.optString("provider").isNotBlank())
                val asset = File(studioRoot, result.optString("file"))
                assertTrue("Scraped stock asset is missing or empty", asset.isFile && asset.length() > 0)
                scrapedAssetName = asset.name
            } catch (error: Throwable) {
                failures += "Wikimedia/Pexels/Pixabay stock scraping/download failed: ${error.message ?: error.javaClass.simpleName}"
            } finally {
                stockJson.delete()
            }

            try {
                val tree = runBlocking { StudioRepository.refreshGallery() }
                val state = StudioRepository.galleryRefreshState.value
                assertTrue("Gallery refresh returned an error: ${state.error}", state.error == null && state.hasLoaded)
                val project = tree.projects.firstOrNull { it.projectId == projectId }
                assertNotNull("Gallery did not index the QA workspace", project)
                val rawNames = project!!.raw.map { it.name }.toSet()
                downloadedProjectName?.let {
                    assertTrue("Gallery is missing the yt-dlp downloaded video $it", it in rawNames)
                }
                scrapedAssetName?.let {
                    assertTrue("Gallery is missing the scraped stock image $it", it in rawNames)
                }
                assertTrue(
                    "Gallery contains neither the yt-dlp nor stock-scraper result",
                    downloadedProjectName != null || scrapedAssetName != null,
                )
            } catch (error: Throwable) {
                failures += "Bridge Gallery indexing/refresh failed: ${error.message ?: error.javaClass.simpleName}"
            } finally {
                // Remove only this test's library artifact and workspace; preserve installed yt-dlp.
                downloadedLibraryPath?.let { relative ->
                    val libraryRoot = File(studioRoot, "library/media").canonicalFile
                    val candidate = resolveStudioPath(studioRoot, relative)
                    if (candidate.parentFile == libraryRoot) candidate.delete()
                }
                workspace.deleteRecursively()
            }

            if (environmentSkips.isNotEmpty()) {
                System.err.println("[ACCEPTANCE] Checks not verified: ${environmentSkips.joinToString(" | ")}")
            }
            assertTrue(
                "Android media-acquisition acceptance is incomplete. Failures:\n" +
                    failures.joinToString("\n") +
                    "\nChecks not verified:\n" +
                    environmentSkips.joinToString("\n"),
                failures.isEmpty() && environmentSkips.isEmpty(),
            )
        }
    }
}
