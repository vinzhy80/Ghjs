package com.contentstudio.app.runtime

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import java.nio.charset.StandardCharsets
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
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun homePromptStreamsFromConfiguredLocalProviderAndPersistsSession() {
        val context = compose.activity
        compose.waitUntil(35 * 60 * 1000L) { LinuxRuntimeManager.isReady.value }
        assertTrue("Bridge health check failed after runtime setup", LinuxRuntimeManager.refreshHealth() != null)

        val previousSessionId = ChatController.activeSessionId.value
        val previousWorkspace = LinuxRuntimeManager.activeWorkspace.value
        val paths = BootstrapInstaller.getPaths(context)
        val providerConfig = File(paths.homeDir, "ContentStudio/config/providers.json")
        val backup = File(context.cacheDir, "providers-before-chat-ui-qa.json")
        val hadProviderConfig = providerConfig.isFile
        providerConfig.parentFile?.mkdirs()
        if (hadProviderConfig) providerConfig.copyTo(backup, overwrite = true)

        val server = ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))
        val requestBody = AtomicReference("")
        val requestReceived = CountDownLatch(1)
        val serverFailure = AtomicReference<Throwable?>(null)
        val serverThread = Thread {
            try {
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
                    requestBody.set(String(body, StandardCharsets.UTF_8))
                    requestReceived.countDown()

                    val events = listOf(
                        "data: {\"id\":\"chatcmpl-qa\",\"model\":\"qa-model\",\"choices\":[{\"index\":0,\"delta\":{\"content\":\"QA_REPLY_OK\"},\"finish_reason\":null}]}\n\n",
                        "data: [DONE]\n\n",
                    ).joinToString("")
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
            ChatController.applyHubSnapshot(activeModels.activeProvider, activeModels.activeModel, activeModels.effort)
            ChatController.setHubQuotaStatus("ok")
            LinuxRuntimeManager.setActiveWorkspace("")

            compose.onNodeWithTag("home_prompt_input").assertIsDisplayed().performTextInput(
                "Reply with the configured local QA response."
            )
            compose.onNodeWithTag("home_prompt_send").assertIsDisplayed().performClick()

            assertTrue(
                "The Home prompt never reached the local OpenAI-compatible endpoint",
                requestReceived.await(45, TimeUnit.SECONDS),
            )
            serverFailure.get()?.let { throw AssertionError("Local provider server failed", it) }
            val captured = JSONObject(requestBody.get())
            assertEquals("qa-model", captured.optString("model"))
            assertTrue("Provider request did not enable streaming", captured.optBoolean("stream"))
            val messages = captured.optJSONArray("messages") ?: throw AssertionError("Provider request omitted messages")
            assertTrue(
                "Provider request did not contain the Home prompt",
                (0 until messages.length()).any { index ->
                    messages.optJSONObject(index)?.optString("content")?.contains("configured local QA response") == true
                },
            )

            compose.waitUntil(60_000) {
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
                item?.optString("role") == "user" && item.optString("content").contains("configured local QA response")
            })
            assertTrue("Persisted history omitted the streamed assistant response", (0 until persistedMessages.length()).any { index ->
                val item = persistedMessages.optJSONObject(index)
                item?.optString("role") == "assistant" && item.optString("content").contains("QA_REPLY_OK")
            })
            assertTrue("Local provider request was not observed", requestBody.get().isNotBlank())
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
            val cleanupSessionId = sessionId.ifBlank {
                ChatController.activeSessionId.value.takeIf { it != previousSessionId }.orEmpty()
            }
            if (cleanupSessionId.isNotBlank() && cleanupSessionId != previousSessionId && !cleanupSessionId.startsWith("local_")) {
                runCatching { LinuxRuntimeManager.deleteSession(cleanupSessionId) }
            }
            if (previousSessionId.isNotBlank() && !previousSessionId.startsWith("local_")) {
                ChatController.loadSession(previousSessionId)
            }
            LinuxRuntimeManager.setActiveWorkspace(previousWorkspace)
            backup.delete()
            runBlocking { StudioRepository.refreshModels() }
        }

        assertFalse("QA local provider server thread did not terminate", serverThread.isAlive)
    }
}
