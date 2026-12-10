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
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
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
        val requestReceived = CountDownLatch(2)
        val serverFailure = AtomicReference<Throwable?>(null)
        val serverThread = Thread {
            try {
                for (requestIndex in 0..1) {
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

                        val events = if (requestIndex == 0) {
                            fun toolCall(index: Int, id: String, args: JSONArray): JSONObject =
                                JSONObject().put("index", index).put("id", id).put("type", "function")
                                    .put("function", JSONObject().put("name", "run_studio_cli")
                                        .put("arguments", JSONObject().put("args", args).toString()))
                            val calls = JSONArray()
                                .put(toolCall(0, "call_project_create", JSONArray()
                                    .put("project").put("create").put("--name").put(qaWorkspace).put("--ratio").put("9:16")))
                                .put(toolCall(1, "call_script_set", JSONArray()
                                    .put("script").put("set").put("--project").put(qaWorkspace).put("--text").put(qaScript)))
                                .put(toolCall(2, "call_split_scenes", JSONArray()
                                    .put("script").put("split-scenes").put("--project").put(qaWorkspace)))
                                .put(toolCall(3, "call_media_assign", JSONArray()
                                    .put("media").put("assign").put("--project").put(qaWorkspace)
                                    .put("--scene").put("0").put("--url")
                                    .put("https://media.w3.org/2010/05/sintel/trailer.mp4")))
                            val event = JSONObject()
                                .put("id", "chatcmpl-qa-tools")
                                .put("model", "qa-model")
                                .put("choices", JSONArray().put(JSONObject()
                                    .put("index", 0)
                                    .put("delta", JSONObject().put("tool_calls", calls))
                                    .put("finish_reason", "tool_calls")))
                            "data: ${event}\n\ndata: [DONE]\n\n"
                        } else {
                            val event = JSONObject()
                                .put("id", "chatcmpl-qa-final")
                                .put("model", "qa-model")
                                .put("choices", JSONArray().put(JSONObject()
                                    .put("index", 0)
                                    .put("delta", JSONObject().put("content", "QA_REPLY_OK"))
                                    .put("finish_reason", null)))
                            "data: ${event}\n\ndata: [DONE]\n\n"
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
                requestReceived.countDown()
            }
        }.apply {
            name = "content-studio-local-provider-qa"
            isDaemon = true
            start()
        }

        var sessionId = ""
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
                "Create a QA project and three-scene script using your project/script tools, then reply exactly QA_REPLY_OK."
            )
            compose.onNodeWithTag("home_prompt_send").assertIsDisplayed().performClick()

            compose.waitUntil(10_000) { ChatController.draftPrompt.value.isBlank() }
            compose.onNodeWithTag("chat_message_input").assertIsDisplayed()
            compose.waitUntil(10_000) {
                ChatController.messages.value.any {
                    it.isUser && it.text.contains("Create a QA project and three-scene script")
                } || !ChatController.lastError.value.isNullOrBlank()
            }
            val promptAccepted = ChatController.messages.value.any {
                it.isUser && it.text.contains("Create a QA project and three-scene script")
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
                requestReceived.await(30, TimeUnit.SECONDS),
            )
            serverFailure.get()?.let { throw AssertionError("Local provider server failed", it) }
            assertEquals("Chat agent did not complete its tool round-trip", 2, requestBodies.size)
            val firstRequest = JSONObject(requestBodies[0])
            assertEquals("qa-model", firstRequest.optString("model"))
            assertTrue("Provider request did not enable streaming", firstRequest.optBoolean("stream"))
            val messages = firstRequest.optJSONArray("messages") ?: throw AssertionError("Provider request omitted messages")
            assertTrue(
                "Provider request did not contain the Home prompt",
                (0 until messages.length()).any { index ->
                    messages.optJSONObject(index)?.optString("content")?.contains("project and three-scene script") == true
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
                ?: throw AssertionError("Second provider request omitted tool history")
            val toolMessages = (0 until secondMessages.length())
                .mapNotNull { secondMessages.optJSONObject(it) }
                .filter { it.optString("role") == "tool" }
            assertEquals("Chat agent did not execute all four Master CLI operations", 4, toolMessages.size)
            assertTrue(
                "Scene split tool result was not returned to the model",
                toolMessages.any { it.optString("content").contains("scenes_count") && it.optString("content").contains("3") },
            )

            compose.waitUntil(300_000) {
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
                item?.optString("role") == "user" && item.optString("content").contains("three-scene script")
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
            assertEquals("Chat agent did not advance the project to visual stage", "visual", projectMetadata.optString("stage"))
            val scenes = projectMetadata.optJSONArray("scenes") ?: throw AssertionError("Project script split produced no scenes")
            val expectedParagraphs = qaScript.split("\n\n")
            assertEquals("Chat agent did not split the script into three scenes", expectedParagraphs.size, scenes.length())
            assertTrue(
                "Generated scene narration does not match the script",
                (0 until scenes.length()).all { index ->
                    scenes.optJSONObject(index)?.optString("narration") == expectedParagraphs[index]
                },
            )
            val assignedVisual = scenes.optJSONObject(0)?.optString("visual").orEmpty()
            assertTrue("Master CLI media assign did not save a project-relative scene asset", assignedVisual.startsWith("assets/"))
            val assignedAsset = File(qaProjectDir, assignedVisual)
            assertTrue("Master CLI media assign did not persist the downloaded scene asset", assignedAsset.isFile && assignedAsset.length() > 0L)
            assertTrue(
                "Media assign tool result was not returned to the chat model",
                toolMessages.any { it.optString("content").contains("scene_index") && it.optString("content").contains("assets/") },
            )
        } finally {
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
