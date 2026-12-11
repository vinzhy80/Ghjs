package com.contentstudio.app.runtime

import android.Manifest
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.rules.RuleChain
import androidx.test.rule.GrantPermissionRule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import java.nio.charset.StandardCharsets
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

/**
 * Exercises the real Home -> Chat UI -> ChatController -> Bridge -> engine
 * route with a loopback OpenAI-compatible endpoint. No external provider,
 * API credential, paid model, or network service is used.
 */
@RunWith(AndroidJUnit4::class)
class ChatUiLocalProviderAcceptanceTest {
    private val compose = createAndroidComposeRule<MainActivity>()

    @get:Rule
    val permissionAndCompose = RuleChain
        .outerRule(GrantPermissionRule.grant(Manifest.permission.POST_NOTIFICATIONS))
        .around(compose)

    @Test
    fun homePromptStreamsFromConfiguredLocalProviderAndPersistsSession() {
        val context = compose.activity
        compose.waitUntil(35 * 60 * 1000L) {
            LinuxRuntimeManager.isReady.value || LinuxRuntimeManager.setupError.value != null
        }
        LinuxRuntimeManager.setupError.value?.let { error ->
            throw AssertionError(
                "Runtime setup failed: $error\n${LinuxRuntimeManager.logs.value.takeLast(40).joinToString("\n")}",
            )
        }
        assertTrue(
            "Runtime setup timed out before readiness. Latest logs:\n${LinuxRuntimeManager.logs.value.takeLast(40).joinToString("\n")}",
            LinuxRuntimeManager.isReady.value,
        )
        assertTrue("Bridge health check failed after runtime setup", LinuxRuntimeManager.refreshHealth() != null)

        val previousSessionId = ChatController.activeSessionId.value
        val previousWorkspace = LinuxRuntimeManager.activeWorkspace.value
        val paths = BootstrapInstaller.getPaths(context)
        val qaWorkspace = "qa_chat_tools_${System.currentTimeMillis()}"
        val qaProjectDir = File(paths.homeDir, "ContentStudio/workspaces/$qaWorkspace")
        val qaScript = "Hook: Back up your photos before your phone is lost.\n\nProblem: A broken phone can erase irreplaceable memories.\n\nSolution: Keep an encrypted copy in a separate location."
        val providerConfig = File(paths.homeDir, "ContentStudio/config/providers.json")
        val backup = File(context.cacheDir, "providers-before-chat-ui-qa.json")
        val hadProviderConfig = providerConfig.isFile
        providerConfig.parentFile?.mkdirs()
        if (hadProviderConfig) providerConfig.copyTo(backup, overwrite = true)

        val server = ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))
        val requestBodies = Collections.synchronizedList(mutableListOf<String>())
        val requestReceived = CountDownLatch(3)
        val serverFailure = AtomicReference<Throwable?>(null)
        val serverThread = Thread {
            try {
                for (requestIndex in 0..2) {
                    server.accept().use { socket ->
                        socket.soTimeout = 30_000
                        val input = socket.getInputStream()
                        val headerBytes = ByteArrayOutputStream()
                        var matched = 0
                        val delimiter = byteArrayOf(13, 10, 13, 10)
                        while (matched < delimiter.size) {
                            val next = input.read()
                            if (next < 0) throw IllegalStateException("Client closed before HTTP headers completed")
                            headerBytes.write(next)
                            matched = if (next.toByte() == delimiter[matched]) matched + 1
                                else if (next.toByte() == delimiter[0]) 1 else 0
                        }
                        val headers = headerBytes.toString(StandardCharsets.US_ASCII.name())
                        val contentLength = headers.lineSequence()
                            .firstOrNull { it.startsWith("Content-Length:", ignoreCase = true) }
                            ?.substringAfter(":")
                            ?.trim()
                            ?.toIntOrNull() ?: 0
                        val body = ByteArray(contentLength)
                        var offset = 0
                        while (offset < contentLength) {
                            val count = input.read(body, offset, contentLength - offset)
                            if (count < 0) throw IllegalStateException("Client closed before request body completed")
                            offset += count
                        }
                        requestBodies.add(String(body, StandardCharsets.UTF_8))
                        requestReceived.countDown()

                        fun toolCall(index: Int, id: String, args: JSONArray): JSONObject =
                            JSONObject().put("index", index).put("id", id).put("type", "function")
                                .put("function", JSONObject().put("name", "run_studio_cli")
                                    .put("arguments", JSONObject().put("args", args).toString()))
                        val events = when (requestIndex) {
                            0 -> {
                        fun eventStream(event: JSONObject): String = buildString {
                            append("data: ").append(event).append('\n')
                            append('\n')
                            append("data: [DONE]").append('\n').append('\n')
                        }
                                val calls = JSONArray()
                                    .put(toolCall(0, "call_project_create", JSONArray()
                                        .put("project").put("create").put("--name").put(qaWorkspace).put("--ratio").put("9:16")))
                                    .put(toolCall(1, "call_script_set", JSONArray()
                                        .put("script").put("set").put("--project").put(qaWorkspace).put("--text").put(qaScript)))
                                    .put(toolCall(2, "call_split_scenes", JSONArray()
                                        .put("script").put("split-scenes").put("--project").put(qaWorkspace)))
                                    .put(toolCall(3, "call_resolve_assets", JSONArray()
                                        .put("resolve-assets").put("--project").put(qaWorkspace)))
                                val event = JSONObject()
                                    .put("id", "chatcmpl-qa-tools-1")
                                    .put("model", "qa-model")
                                    .put("choices", JSONArray().put(JSONObject()
                                        .put("index", 0)
                                        .put("delta", JSONObject().put("tool_calls", calls))
                                        .put("finish_reason", "tool_calls")))
                                eventStream(event)
                            }
                            1 -> {
                                val firstTurnMessages = JSONObject(requestBodies[1]).optJSONArray("messages")
                                    ?: throw AssertionError("Second provider request omitted first tool results")
                                val firstToolMessages = (0 until firstTurnMessages.length())
                                    .mapNotNull { firstTurnMessages.optJSONObject(it) }
                                    .filter { it.optString("role") == "tool" }
                                val resolvedAssets = firstToolMessages
                                    .mapNotNull { runCatching { JSONObject(it.optString("content")) }.getOrNull() }
                                    .firstOrNull { it.has("resolved") && it.has("failed") }
                                    ?: throw AssertionError("First tool batch omitted resolve-assets report")
                                if (resolvedAssets.optString("status") != "ok" ||
                                    resolvedAssets.optInt("resolved") != 3 ||
                                    resolvedAssets.optInt("failed") != 0) {
                                    throw AssertionError("Automatic stock asset resolution failed: $resolvedAssets")
                                }
                                val calls = JSONArray()
                                    .put(toolCall(0, "call_voice_generate", JSONArray()
                                        .put("voice").put("generate").put("--project").put(qaWorkspace)
                                        .put("--voice").put("en-US-BrianMultilingualNeural")))
                                    .put(toolCall(1, "call_voice_master", JSONArray()
                                        .put("voice").put("master").put("--project").put(qaWorkspace)
                                        .put("--preset").put("podcast")))
                                    .put(toolCall(2, "call_render_start", JSONArray()
                                        .put("render").put("start").put("--project").put(qaWorkspace)))
                                val event = JSONObject()
                                    .put("id", "chatcmpl-qa-tools-2")
                                    .put("model", "qa-model")
                                    .put("choices", JSONArray().put(JSONObject()
                                        .put("index", 0)
                                        .put("delta", JSONObject().put("tool_calls", calls))
                                        .put("finish_reason", "tool_calls")))
                                eventStream(event)
                            }
                            else -> {
                                val event = JSONObject()
                                    .put("id", "chatcmpl-qa-final")
                                    .put("model", "qa-model")
                                    .put("choices", JSONArray().put(JSONObject()
                                        .put("index", 0)
                                        .put("delta", JSONObject().put("content", "QA_REPLY_OK"))
                                        .put("finish_reason", null)))
                                eventStream(event)
                            }
                        }
                        val bytes = events.toByteArray(StandardCharsets.UTF_8)
                        val responseHeaders = (
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/event-stream; charset=utf-8\r\n" +
                            "Cache-Control: no-cache\r\n" +
                            "Connection: close\r\n" +
                            "Content-Length: ${bytes.size}\r\n\r\n"
                        ).toByteArray(StandardCharsets.US_ASCII)
                        socket.getOutputStream().apply {
                            write(responseHeaders)
                            write(bytes)
                            flush()
                        }
                    }
                }
            } catch (error: Throwable) {
                serverFailure.set(error)
                while (requestReceived.count > 0) requestReceived.countDown()
            }
        }.apply {
            name = "content-studio-local-provider-qa"
            isDaemon = true
            start()
        }

        var sessionId = ""
        var exportedMediaStoreUri: String? = null
        try {
            val configPayload = JSONObject().apply {
                put("active_provider", "custom")
                put("active_model", "qa-model")
                put("reasoning_effort", "medium")
                put("auto_fallback", false)
                put("custom", JSONObject().apply {
                    put("base_url", "http://127.0.0.1:${server.localPort}/v1")
                    put("api_key", "local-qa-only")
                    put("model_id", "qa-model")
                    put("label", "Local QA")
                    put("multimodal", false)
                })
            }
            val saved = StudioApiClient.postBlocking("/api/settings/providers", configPayload)
            assertTrue("Could not install isolated local provider config: ${saved.body}", saved.isOk)
            val activeModels = runBlocking { StudioRepository.refreshModels() }
            assertEquals("Custom local QA provider was not loaded from Bridge settings", "custom", activeModels.activeProvider)
            assertEquals("qa-model", activeModels.activeModel)
            assertFalse("Local QA must never fall back to an external provider", activeModels.autoFallback)
            compose.runOnUiThread {
                ChatController.applyHubSnapshot(activeModels.activeProvider, activeModels.activeModel, activeModels.effort)
                ChatController.setHubQuotaStatus("ok")
                ChatController.clearError()
                LinuxRuntimeManager.setActiveWorkspace("")
            }

            compose.onNodeWithTag("home_prompt_input").assertIsDisplayed().performTextInput(
                "Use run_studio_cli in this exact order: project create --name $qaWorkspace --ratio 9:16; " +
                    "script set --project $qaWorkspace --text <the supplied three-paragraph QA script>; " +
                    "script split-scenes --project $qaWorkspace; " +
                    "resolve-assets --project $qaWorkspace; " +
                    "voice generate --project $qaWorkspace --voice en-US-BrianMultilingualNeural; " +
                    "voice master --project $qaWorkspace --preset podcast; " +
                    "render start --project $qaWorkspace. Do not skip any command. After the render job starts, reply exactly QA_REPLY_OK."
            )
            compose.onNodeWithTag("home_prompt_send").assertIsDisplayed().performClick()

            compose.waitUntil(10_000) { ChatController.draftPrompt.value.isBlank() }
            compose.onNodeWithTag("chat_message_input").assertIsDisplayed()
            compose.waitUntil(10_000) {
                ChatController.messages.value.any {
                    it.isUser && it.text.contains("Use run_studio_cli in this exact order")
                } || !ChatController.lastError.value.isNullOrBlank()
            }
            val promptAccepted = ChatController.messages.value.any {
                it.isUser && it.text.contains("Use run_studio_cli in this exact order")
            }
            assertTrue(
                "Home prompt was not accepted by ChatController. provider=${ChatController.hubProvider.value}, " +
                    "model=${ChatController.hubModel.value}, quota=${ChatController.hubQuotaStatus.value}, " +
                    "session=${ChatController.activeSessionId.value}, lastError=${ChatController.lastError.value}, " +
                    "draftPrompt=${ChatController.draftPrompt.value}, messages=${ChatController.messages.value.map { it.text.take(100) }}",
                promptAccepted,
            )
            assertTrue(
                "The Home prompt never reached the local OpenAI-compatible endpoint. provider=${ChatController.hubProvider.value}, " +
                    "model=${ChatController.hubModel.value}, lastError=${ChatController.lastError.value}, " +
                    "messages=${ChatController.messages.value.map { it.text.take(100) }}",
                requestReceived.await(15, TimeUnit.MINUTES),
            )
            serverFailure.get()?.let { throw AssertionError("Local provider server failed", it) }
            assertEquals("Chat agent did not complete all three tool turns", 3, requestBodies.size)
            val firstRequest = JSONObject(requestBodies[0])
            assertEquals("qa-model", firstRequest.optString("model"))
            assertTrue("Provider request did not enable streaming", firstRequest.optBoolean("stream"))
            val messages = firstRequest.optJSONArray("messages") ?: throw AssertionError("Provider request omitted messages")
            assertTrue(
                "Provider request did not contain the Home prompt",
                (0 until messages.length()).any { index ->
                    messages.optJSONObject(index)?.optString("content")?.contains("Use run_studio_cli in this exact order") == true
                },
            )
            val tools = firstRequest.optJSONArray("tools") ?: throw AssertionError("Chat agent omitted its tool schema")
            assertTrue(
                "Chat agent did not expose the Master CLI tool",
                (0 until tools.length()).any { index ->
                    tools.optJSONObject(index)?.optJSONObject("function")?.optString("name") == "run_studio_cli"
                },
            )
            val secondMessages = JSONObject(requestBodies[1]).optJSONArray("messages")
                ?: throw AssertionError("Second provider request omitted first-turn tool history")
            val firstToolMessages = (0 until secondMessages.length())
                .mapNotNull { secondMessages.optJSONObject(it) }
                .filter { it.optString("role") == "tool" }
            assertEquals("Chat agent did not execute the first four Master CLI operations", 4, firstToolMessages.size)
            assertTrue(
                "Scene split tool result was not returned to the model",
                firstToolMessages.any { it.optString("content").contains("scenes_count") && it.optString("content").contains("3") },
            )
            val assetReport = firstToolMessages
                .mapNotNull { runCatching { JSONObject(it.optString("content")) }.getOrNull() }
                .firstOrNull { it.has("resolved") && it.has("failed") }
                ?: throw AssertionError("Asset router report was not returned to the model")
            assertEquals("Asset router did not resolve all three scenes", 3, assetReport.optInt("resolved"))
            assertEquals("Asset router reported failed scenes", 0, assetReport.optInt("failed"))
            assertEquals("Asset router write-back was not verified", "updated", assetReport.optJSONObject("write_back")?.optString("status"))
            val thirdMessages = JSONObject(requestBodies[2]).optJSONArray("messages")
                ?: throw AssertionError("Third provider request omitted second-turn tool history")
            val toolMessages = (0 until thirdMessages.length())
                .mapNotNull { thirdMessages.optJSONObject(it) }
                .filter { it.optString("role") == "tool" }
            assertEquals("Chat agent did not execute all seven Master CLI operations", 7, toolMessages.size)
            assertTrue("TTS result was not returned to the Chat model", toolMessages.any { it.optString("content").contains("vo_file") })
            val masterResult = toolMessages
                .mapNotNull { runCatching { JSONObject(it.optString("content")) }.getOrNull() }
                .firstOrNull { it.has("mastered_file") && it.has("source_file") }
                ?: throw AssertionError("Voice mastering result was not returned to the Chat model")
            assertEquals("Voice mastering did not complete successfully", "ok", masterResult.optString("status"))
            assertTrue("Asset router result was not returned to the Chat model", toolMessages.any { it.optString("content").contains("resolved") && it.optString("content").contains("write_back") })
            assertTrue("Render result was not returned to the Chat model", toolMessages.any { it.optString("content").contains("job_id") })

            compose.waitUntil(900_000) {
                !ChatController.isStreaming.value &&
                    ChatController.messages.value.any { !it.isUser && it.text.contains("QA_REPLY_OK") }
            }
            compose.onNodeWithTag("chat_message_input").assertIsDisplayed()
            compose.onNodeWithTag("chat_message_send").assertIsDisplayed()
            compose.onNodeWithText("QA_REPLY_OK", substring = true).assertIsDisplayed()

            sessionId = ChatController.activeSessionId.value
            assertTrue("Chat UI did not resolve a persistent Bridge session ID", sessionId.isNotBlank())
            assertTrue("Home prompt reused the pre-existing user session", sessionId != previousSessionId)
            val sessions = LinuxRuntimeManager.listSessions()
            assertEquals("Bridge session listing failed after UI response", "ok", sessions.optString("status"))
            val stored = sessions.optJSONArray("sessions") ?: throw AssertionError("Bridge returned no session list")
            val savedSession = (0 until stored.length())
                .mapNotNull { stored.optJSONObject(it) }
                .firstOrNull { it.optString("id") == sessionId }
            assertTrue("Completed Chat UI session was not persisted by Bridge", (savedSession?.optInt("message_count") ?: 0) >= 2)
            val persisted = LinuxRuntimeManager.getSession(sessionId)
            assertEquals("Bridge could not reload the completed session", "ok", persisted.optString("status"))
            val persistedMessages = persisted.optJSONObject("session")?.optJSONArray("messages")
                ?: throw AssertionError("Persisted session did not contain its message history")
            assertTrue("Persisted history omitted the Home prompt", (0 until persistedMessages.length()).any { index ->
                val item = persistedMessages.optJSONObject(index)
                item?.optString("role") == "user" && item.optString("content").contains("Use run_studio_cli in this exact order")
            })
            assertTrue("Persisted history omitted the streamed assistant response", (0 until persistedMessages.length()).any { index ->
                val item = persistedMessages.optJSONObject(index)
                item?.optString("role") == "assistant" && item.optString("content").contains("QA_REPLY_OK")
            })
            assertTrue("Local provider request was not observed", requestBodies.isNotEmpty())
            assertTrue("Chat agent did not create the QA project workspace", qaProjectDir.isDirectory)
            val scriptFile = File(qaProjectDir, "scripts/main.txt")
            assertTrue("Chat agent did not persist the project script", scriptFile.isFile)
            assertEquals("Chat agent persisted a different script", qaScript, scriptFile.readText())
            val projectMetadata = JSONObject(File(qaProjectDir, "project.json").readText())
            assertEquals("Chat agent did not preserve the requested aspect ratio", "9:16", projectMetadata.optString("aspect_ratio"))
            val audioMetadata = projectMetadata.optJSONObject("audio")
                ?: throw AssertionError("Chat agent did not persist project audio metadata")
            val voiceoverPath = audioMetadata.optString("vo_file")
            assertTrue(
                "Chat agent did not persist the mastered voiceover reference",
                voiceoverPath.startsWith("audio/vo_master_podcast.mp3"),
            )
            val sourceVoiceoverPath = audioMetadata.optString("vo_source_file")
            assertTrue(
                "Chat agent did not preserve the source TTS path",
                sourceVoiceoverPath.startsWith("audio/tts_"),
            )
            val voiceoverFile = File(qaProjectDir, voiceoverPath)
            val sourceVoiceoverFile = File(qaProjectDir, sourceVoiceoverPath)
            assertTrue("Mastered voiceover file is missing or empty", voiceoverFile.isFile && voiceoverFile.length() > 0L)
            assertTrue("Original generated TTS file is missing or empty", sourceVoiceoverFile.isFile && sourceVoiceoverFile.length() > 0L)

            val masterProbeFile = File(context.cacheDir, "local-chat-qa-master-voice-ffprobe.json")
            val masterProbeCommand =
                "ffprobe -v error -show_entries stream=codec_type -of json \"${voiceoverFile.absolutePath}\" > \"${masterProbeFile.absolutePath}\" && test -s \"${masterProbeFile.absolutePath}\""
            assertEquals(
                "FFprobe could not inspect the mastered voiceover",
                0,
                LinuxRuntimeManager.runInPrefix(context, masterProbeCommand),
            )
            val masterStreams = JSONObject(masterProbeFile.readText()).optJSONArray("streams")
                ?: throw AssertionError("Mastered voiceover FFprobe returned no streams")
            assertTrue(
                "Mastered voiceover contains no decodable audio stream",
                (0 until masterStreams.length()).any {
                    masterStreams.optJSONObject(it)?.optString("codec_type") == "audio"
                },
            )
            masterProbeFile.delete()
            val scenes = projectMetadata.optJSONArray("scenes") ?: throw AssertionError("Project script split produced no scenes")
            val expectedParagraphs = qaScript.split("\n\n")
            assertEquals("Chat agent did not split the script into three scenes", expectedParagraphs.size, scenes.length())
            assertTrue(
                "Generated scene narration does not match the script",
                (0 until scenes.length()).all { index ->
                    scenes.optJSONObject(index)?.optString("narration") == expectedParagraphs[index]
                },
            )
            for (index in 0 until scenes.length()) {
                val scene = scenes.getJSONObject(index)
                assertEquals("Scene source did not default to free stock", "stock", scene.optString("source_type"))
                assertTrue("Scene visual_goal is missing", scene.optString("visual_goal").isNotBlank())
                assertTrue("Scene search keywords are missing", (scene.optJSONArray("keywords")?.length() ?: 0) > 0)
                assertTrue("Scene style_anchor field is missing", scene.has("style_anchor"))
                assertTrue("Scene deterministic seed is missing", scene.optInt("seed", -1) >= 0)
            }
            val assignedVisuals = (0 until scenes.length()).map { index ->
                scenes.optJSONObject(index)?.optString("visual").orEmpty()
            }
            assertTrue("Not every generated scene has a project-relative asset", assignedVisuals.all { it.startsWith("assets/") })
            assertTrue(
                "One or more generated scene assets are missing",
                assignedVisuals.all { File(qaProjectDir, it).isFile && File(qaProjectDir, it).length() > 0L },
            )
            val renderToolResult = toolMessages
                .mapNotNull { runCatching { JSONObject(it.optString("content")) }.getOrNull() }
                .firstOrNull { it.optString("job_id").startsWith("render_") }
                ?: throw AssertionError("Render start did not return a Bridge job ID")
            val completedRender = ProductionFlowAcceptanceSupport.awaitCompletedRenderJob(
                qaWorkspace,
                renderToolResult.optString("job_id"),
            )
            exportedMediaStoreUri = ProductionFlowAcceptanceSupport.assertRenderedOutputGalleryAndMediaStore(
                context,
                qaWorkspace,
                completedRender,
            )
        } finally {
            runCatching { ProductionFlowAcceptanceSupport.cancelActiveRenderForCleanup(qaWorkspace) }
            runCatching { ProductionFlowAcceptanceSupport.deleteMediaStoreExport(context, exportedMediaStoreUri) }
            runCatching { server.close() }
            runCatching { serverThread.join(2_000) }
            if (hadProviderConfig && backup.isFile) {
                val restore = File(providerConfig.parentFile, "providers.json.qa-restore")
                backup.copyTo(restore, overwrite = true)
                if (!restore.renameTo(providerConfig)) {
                    restore.copyTo(providerConfig, overwrite = true)
                    restore.delete()
                }
            } else {
                providerConfig.delete()
            }
            runCatching {
                val restored = runBlocking { LinuxRuntimeManager.getHubSettings() }
                compose.runOnUiThread {
                    if (restored != null) {
                        ChatController.applyHubSnapshot(
                            restored.activeProvider,
                            restored.activeModel,
                            restored.effort,
                        )
                    } else {
                        ChatController.setHubSelection("auto", "smart-auto", "medium")
                    }
                }
            }
            val cleanupSessionId = sessionId.ifBlank {
                ChatController.activeSessionId.value.takeIf { it != previousSessionId }.orEmpty()
            }
            if (cleanupSessionId.isNotBlank() && cleanupSessionId != previousSessionId && !cleanupSessionId.startsWith("local_")) {
                runCatching { LinuxRuntimeManager.deleteSession(cleanupSessionId) }
            }
            if (qaProjectDir.exists()) {
                // The downloader also keeps a uniquely named copy in the media library.
                runCatching {
                    File(qaProjectDir, "assets").listFiles()
                        ?.filter { it.isFile && it.name.startsWith("download-") }
                        ?.forEach { File(paths.homeDir, "ContentStudio/library/media/" + it.name).delete() }
                }
                runCatching { StudioRepository.deleteWorkspace(qaWorkspace) }
            }
            compose.runOnUiThread {
                if (previousSessionId.isNotBlank() && !previousSessionId.startsWith("local_")) {
                    ChatController.loadSession(previousSessionId)
                }
                LinuxRuntimeManager.setActiveWorkspace(previousWorkspace)
            }
            backup.delete()
            runBlocking { StudioRepository.refreshModels() }
        }

        assertFalse("QA local provider server thread did not terminate", serverThread.isAlive)
    }
}
