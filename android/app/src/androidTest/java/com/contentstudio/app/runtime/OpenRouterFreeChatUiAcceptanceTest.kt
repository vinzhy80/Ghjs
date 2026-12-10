package com.contentstudio.app.runtime

import android.Manifest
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
import org.junit.rules.RuleChain
import androidx.test.rule.GrantPermissionRule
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
    private val compose = createAndroidComposeRule<MainActivity>()

    @get:Rule
    val permissionAndCompose = RuleChain
        .outerRule(GrantPermissionRule.grant(Manifest.permission.POST_NOTIFICATIONS))
        .around(compose)

    @Test
    fun homePromptStreamsFromVerifiedFreeProviderAndPersistsSession() {
        val arguments = InstrumentationRegistry.getArguments()
        val apiKey = arguments.getString("OPENROUTER_API_KEY")?.trim().orEmpty()
        val model = arguments.getString("OPENROUTER_FREE_MODEL")?.trim().orEmpty()
        assertTrue("Android acceptance did not receive the OpenRouter test credential", apiKey.isNotBlank())
        assertTrue("Android acceptance did not receive a verified :free model", model.endsWith(":free"))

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
        val qaWorkspace = "qa_openrouter_live_${System.currentTimeMillis()}"
        val qaProjectDir = File(paths.homeDir, "ContentStudio/workspaces/$qaWorkspace")
        val qaScript = "Hook: Back up your photos before your phone is lost.\n\nProblem: A broken phone can erase irreplaceable memories.\n\nSolution: Keep an encrypted copy in a separate location."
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

            val prompt = """
                Use the run_studio_cli tool to execute these four operations in order:
                1. project create --name $qaWorkspace --ratio 9:16
                2. script set --project $qaWorkspace --text "$qaScript"
                3. script split-scenes --project $qaWorkspace
                4. media assign --project $qaWorkspace --scene 0 --url https://media.w3.org/2010/05/sintel/trailer.mp4
                Do not claim completion until all four tool results confirm success.
                Afterward reply exactly CONTENTSTUDIO_OPENROUTER_UI_OK.
            """.trimIndent()
            compose.onNodeWithTag("home_prompt_input").assertIsDisplayed().performTextInput(prompt)
            compose.onNodeWithTag("home_prompt_send").assertIsDisplayed().performClick()

            compose.waitUntil(420_000L) {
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
            assertTrue("Live provider did not execute Master CLI project creation", qaProjectDir.isDirectory)
            val scriptFile = File(qaProjectDir, "scripts/main.txt")
            assertTrue("Live provider did not persist the generated project script", scriptFile.isFile)
            assertEquals("Live provider persisted an incorrect project script", qaScript, scriptFile.readText())
            val projectMetadata = JSONObject(File(qaProjectDir, "project.json").readText())
            assertEquals("Live provider did not preserve the requested project ratio", "9:16", projectMetadata.optString("aspect_ratio"))
            assertEquals("Live provider did not advance the project to visual stage", "visual", projectMetadata.optString("stage"))
            val scenes = projectMetadata.optJSONArray("scenes")
                ?: throw AssertionError("Live provider's script split produced no scenes")
            val expectedParagraphs = qaScript.split("\n\n")
            assertEquals("Live provider did not split the script into three scenes", 3, scenes.length())
            assertTrue(
                "Live provider scene narration does not match the script",
                (0 until scenes.length()).all { index ->
                    scenes.optJSONObject(index)?.optString("narration") == expectedParagraphs[index]
                },
            )
            val assignedVisual = scenes.optJSONObject(0)?.optString("visual").orEmpty()
            assertTrue("Live Chat provider did not assign the downloaded project asset to a scene", assignedVisual.startsWith("assets/"))
            val assignedAsset = File(qaProjectDir, assignedVisual)
            assertTrue("Live Chat provider scene asset is missing or empty", assignedAsset.isFile && assignedAsset.length() > 0L)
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
            if (qaProjectDir.exists()) {
                // Delete only the uniquely named QA media library copy.
                runCatching {
                    File(qaProjectDir, "assets").listFiles()
                        ?.filter { it.isFile && it.name.startsWith("download-") }
                        ?.forEach { File(paths.homeDir, "ContentStudio/library/media/" + it.name).delete() }
                }
                runCatching { StudioRepository.deleteWorkspace(qaWorkspace) }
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
