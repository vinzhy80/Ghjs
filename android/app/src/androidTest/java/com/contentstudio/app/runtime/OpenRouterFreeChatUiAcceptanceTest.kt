package com.contentstudio.app.runtime

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/**
 * Runs a real zero-priced OpenRouter model through the production Home -> Chat UI
 * -> ChatController -> Bridge -> provider stream path. The workflow supplies the
 * API key and a model already verified by verify_openrouter_free_live.py.
 *
 * The provider configuration, session, and workspace are restored in finally.
 * The test never prints the API key or includes it in assertion messages.
 */
@RunWith(AndroidJUnit4::class)
class OpenRouterFreeChatUiAcceptanceTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun homePromptStreamsFromVerifiedFreeProviderAndPersistsSession() {
        val arguments = InstrumentationRegistry.getArguments()
        val apiKey = arguments.getString("OPENROUTER_API_KEY")?.trim().orEmpty()
        val model = arguments.getString("OPENROUTER_FREE_MODEL")?.trim().orEmpty()
        assertTrue("Android acceptance did not receive the OpenRouter test credential", apiKey.isNotBlank())
        assertTrue("Android acceptance did not receive a verified :free model", model.endsWith(":free"))

        val context = compose.activity
        compose.waitUntil(35 * 60 * 1000L) { LinuxRuntimeManager.isReady.value }
        assertTrue("Bridge health check failed after runtime setup", LinuxRuntimeManager.refreshHealth() != null)

        val previousSessionId = ChatController.activeSessionId.value
        val previousWorkspace = LinuxRuntimeManager.activeWorkspace.value
        val paths = BootstrapInstaller.getPaths(context)
        val providerConfig = File(paths.homeDir, "ContentStudio/config/providers.json")
        val backup = File(context.cacheDir, "providers-before-openrouter-ui-qa.json")
        val hadProviderConfig = providerConfig.isFile
        providerConfig.parentFile?.mkdirs()
        if (hadProviderConfig) providerConfig.copyTo(backup, overwrite = true)

        var sessionId = ""
        try {
            val configPayload = JSONObject().apply {
                put("active_provider", "custom")
                put("active_model", model)
                put("reasoning_effort", "medium")
                put("auto_fallback", false)
                put("custom", JSONObject().apply {
                    put("base_url", "https://openrouter.ai/api/v1")
                    put("api_key", apiKey)
                    put("model_id", model)
                    put("label", "OpenRouter Free Device QA")
                    put("multimodal", false)
                })
            }
            val saved = StudioApiClient.postBlocking("/api/settings/providers", configPayload)
            assertTrue("Could not install isolated OpenRouter provider config", saved.isOk)

            val activeModels = runBlocking { StudioRepository.refreshModels() }
            assertEquals("Chat UI did not load the custom OpenRouter endpoint", "custom", activeModels.activeProvider)
            assertEquals("Chat UI did not load the exact zero-priced model", model, activeModels.activeModel)
            assertFalse("Live provider QA must not fall back to another provider", activeModels.autoFallback)
            ChatController.applyHubSnapshot(
                activeModels.activeProvider,
                activeModels.activeModel,
                activeModels.effort,
            )
            ChatController.setHubQuotaStatus("ok")
            LinuxRuntimeManager.setActiveWorkspace("")

            val prompt = "Reply exactly with CONTENTSTUDIO_OPENROUTER_UI_OK and no other text. Do not call tools."
            compose.onNodeWithTag("home_prompt_input").assertIsDisplayed().performTextInput(prompt)
            compose.onNodeWithTag("home_prompt_send").assertIsDisplayed().performClick()

            compose.waitUntil(180_000L) {
                !ChatController.isStreaming.value &&
                    ChatController.messages.value.any {
                        !it.isUser && it.text.contains("CONTENTSTUDIO_OPENROUTER_UI_OK")
                    }
            }
            compose.onNodeWithTag("chat_message_input").assertIsDisplayed()
            compose.onNodeWithTag("chat_message_send").assertIsDisplayed()
            compose.onNodeWithText("CONTENTSTUDIO_OPENROUTER_UI_OK", substring = true).assertIsDisplayed()

            sessionId = ChatController.activeSessionId.value
            assertTrue("Live Chat UI did not resolve a persistent Bridge session ID", sessionId.isNotBlank())
            assertTrue("Live Chat UI reused the pre-existing user session", sessionId != previousSessionId)

            val sessions = LinuxRuntimeManager.listSessions()
            assertEquals("Bridge session listing failed after live provider response", "ok", sessions.optString("status"))
            val stored = sessions.optJSONArray("sessions")
                ?: throw AssertionError("Bridge returned no session list after live provider response")
            val savedSession = (0 until stored.length())
                .mapNotNull { stored.optJSONObject(it) }
                .firstOrNull { it.optString("id") == sessionId }
            assertTrue(
                "Live provider session was not persisted by Bridge",
                (savedSession?.optInt("message_count") ?: 0) >= 2,
            )

            val persisted = LinuxRuntimeManager.getSession(sessionId)
            assertEquals("Bridge could not reload the live provider session", "ok", persisted.optString("status"))
            val persistedMessages = persisted.optJSONObject("session")?.optJSONArray("messages")
                ?: throw AssertionError("Persisted live provider session omitted message history")
            assertTrue(
                "Persisted live provider session omitted the Home prompt",
                (0 until persistedMessages.length()).any { index ->
                    val item = persistedMessages.optJSONObject(index)
                    item?.optString("role") == "user" &&
                        item.optString("content").contains("CONTENTSTUDIO_OPENROUTER_UI_OK")
                },
            )
            assertTrue(
                "Persisted live provider session omitted the streamed assistant response",
                (0 until persistedMessages.length()).any { index ->
                    val item = persistedMessages.optJSONObject(index)
                    item?.optString("role") == "assistant" &&
                        item.optString("content").contains("CONTENTSTUDIO_OPENROUTER_UI_OK")
                },
            )
        } finally {
            if (hadProviderConfig && backup.isFile) {
                val restore = File(providerConfig.parentFile, "providers.json.openrouter-qa-restore")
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
            if (cleanupSessionId.isNotBlank() &&
                cleanupSessionId != previousSessionId &&
                !cleanupSessionId.startsWith("local_")
            ) {
                runCatching { LinuxRuntimeManager.deleteSession(cleanupSessionId) }
            }
            if (previousSessionId.isNotBlank() && !previousSessionId.startsWith("local_")) {
                runCatching { ChatController.loadSession(previousSessionId) }
            }
            LinuxRuntimeManager.setActiveWorkspace(previousWorkspace)
            backup.delete()
            runBlocking { StudioRepository.refreshModels() }
        }
    }
}
