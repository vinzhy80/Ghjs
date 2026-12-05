package com.contentstudio.app.ui.screens

import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.ChatController
import com.contentstudio.app.runtime.LinuxRuntimeManager
import com.contentstudio.app.runtime.StudioForegroundService
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.screens.gallery.GalleryScreen
import com.contentstudio.app.ui.screens.home.HomeScreen
import com.contentstudio.app.ui.screens.settings.SettingsHomeScreen
import com.contentstudio.app.ui.screens.workspace.WorkspaceDetailsScreen
import com.contentstudio.app.ui.screens.workspace.WorkspaceListScreen
import com.contentstudio.app.ui.theme.StudioDesignSystem
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.TextMuted
import com.contentstudio.app.ui.theme.TextPrimary
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** Kerangka aplikasi: navigasi tunggal, sticky workspace, dan hierarki tombol Back. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AppShell(modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val stack = remember { mutableStateListOf<StudioRoute>(StudioRoute.Home) }
    var stickyWorkspace by remember { mutableStateOf<String?>(null) }
    var exitArmedAt by remember { mutableLongStateOf(0L) }

    val route = stack.lastOrNull() ?: StudioRoute.Home
    val isImeVisible = WindowInsets.isImeVisible
    val colors = StudioPalette.current
    val userStopped by StudioSettings.runtimeUserStopped.collectAsState()

    LaunchedEffect(Unit) {
        ChatController.ensureInitialized()
        StudioRepository.bootstrap()
    }

    fun push(next: StudioRoute) {
        stack.add(next)
    }

    fun goRoot(next: StudioRoute) {
        stack.clear()
        stack.add(StudioRoute.Home)
        if (next !== StudioRoute.Home) stack.add(next)
    }

    fun openWorkspace(name: String) {
        if (name.isBlank()) return
        stickyWorkspace = name
        LinuxRuntimeManager.setActiveWorkspace(name)
        push(StudioRoute.Workspace(name))
    }

    fun selectTab(tab: StudioTab) {
        when (tab) {
            StudioTab.HOME -> goRoot(StudioRoute.Home)
            StudioTab.GALLERY -> goRoot(StudioRoute.Gallery)
            StudioTab.WORKSPACE -> when (route) {
                is StudioRoute.Workspace -> {
                    // Mengetuk tab Workspace sekali lagi saat di 3B naik ke 3A.
                    stack.removeAt(stack.lastIndex)
                    if (stack.lastOrNull() !is StudioRoute.WorkspaceList) {
                        stack.add(StudioRoute.WorkspaceList)
                    }
                }

                is StudioRoute.WorkspaceList -> {
                    val sticky = stickyWorkspace
                    if (sticky != null) openWorkspace(sticky)
                }

                else -> {
                    // Kembali ke Workspace selalu membuka 3B terakhir (sticky state).
                    val sticky = stickyWorkspace
                    stack.clear()
                    stack.add(StudioRoute.Home)
                    if (sticky != null) openWorkspace(sticky) else push(StudioRoute.WorkspaceList)
                }
            }
        }
    }

    BackHandler {
        when (route) {
            is StudioRoute.Workspace -> {
                stack.removeAt(stack.lastIndex)
                if (stack.lastOrNull() !is StudioRoute.WorkspaceList) {
                    stack.add(StudioRoute.WorkspaceList)
                }
            }

            is StudioRoute.WorkspaceList, is StudioRoute.Gallery -> goRoot(StudioRoute.Home)

            is StudioRoute.Home -> {
                val now = System.currentTimeMillis()
                if (now - exitArmedAt < 2000L) {
                    (context as? android.app.Activity)?.finish()
                } else {
                    exitArmedAt = now
                    Toast.makeText(context, "Tekan sekali lagi untuk keluar", Toast.LENGTH_SHORT).show()
                }
            }

            else -> if (stack.size > 1) stack.removeAt(stack.lastIndex)
        }
    }

    val showBottomBar = !isImeVisible && when (route) {
        is StudioRoute.Home,
        is StudioRoute.WorkspaceList,
        is StudioRoute.Workspace,
        is StudioRoute.Gallery -> true

        else -> false
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(StudioDesignSystem.BgCanvas)
            .imePadding()
    ) {
        if (userStopped) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(colors.surface)
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Mesin Lokal Berhenti",
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    color = colors.textPrimary
                )
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .background(colors.action)
                        .clickable {
                            StudioSettings.setRuntimeUserStopped(false)
                            StudioForegroundService.start(context)
                            Thread {
                                LinuxRuntimeManager.ensureServerRunning(context)
                            }.start()
                        }
                        .padding(horizontal = 12.dp, vertical = 6.dp)
                ) {
                    Text(
                        text = "Nyalakan",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                        color = colors.onAction
                    )
                }
            }
        }
        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
        ) {
            when (route) {
                is StudioRoute.Home -> HomeScreen(
                    onOpenSettings = { push(StudioRoute.Settings) },
                    onSendPrompt = { text, researchMode, selectedMode ->
                        val selectedProvider = when (selectedMode.trim().lowercase()) {
                            "gemini" -> "gemini"
                            "groq" -> "groq"
                            "openrouter" -> "openrouter"
                            "antigravity" -> "antigravity"
                            "custom" -> "custom"
                            else -> "auto"
                        }
                        // Keep the Home selection authoritative for the first Chat request.
                        val selectedEffort = ChatController.hubEffort.value
                        ChatController.setHubSelection(
                            selectedProvider,
                            "smart-auto",
                            selectedEffort
                        )
                        // Persist selection so subsequent turns and app restarts do not revert to Auto.
                        val hubSettings = JSONObject().apply {
                            put("active_provider", selectedProvider)
                            put("active_model", "smart-auto")
                            put("reasoning_effort", selectedEffort)
                            put("auto_fallback", selectedProvider == "auto")
                        }
                        scope.launch(Dispatchers.IO) {
                            val saved = LinuxRuntimeManager.saveHubSettings(hubSettings)
                            if (saved.optString("status") != "ok") {
                                withContext(Dispatchers.Main) {
                                    Toast.makeText(
                                        context,
                                        "Pilihan AI aktif di sesi ini, tetapi gagal disimpan untuk sesi berikutnya",
                                        Toast.LENGTH_LONG
                                    ).show()
                                }
                            }
                        }
                        ChatController.requestNewSessionOnNextSend()
                        ChatController.setDraftPrompt(text, researchMode)
                        push(StudioRoute.Chat)
                    },
                    onOpenWorkspace = { name -> openWorkspace(name) },
                )

                is StudioRoute.WorkspaceList -> WorkspaceListScreen(
                    onOpenWorkspace = { name -> openWorkspace(name) },
                )

                is StudioRoute.Workspace -> WorkspaceDetailsScreen(
                    workspaceName = route.name,
                    onBack = {
                        stack.removeAt(stack.lastIndex)
                        if (stack.lastOrNull() !is StudioRoute.WorkspaceList) {
                            stack.add(StudioRoute.WorkspaceList)
                        }
                    },
                    onOpenBoard = { push(StudioRoute.Board(route.name)) },
                    onOpenVoice = { push(StudioRoute.Voice(route.name)) },
                    onOpenChat = { push(StudioRoute.Chat) },
                )

                is StudioRoute.Gallery -> GalleryScreen()

                is StudioRoute.Settings -> SettingsHomeScreen(
                    onBack = { if (stack.size > 1) stack.removeAt(stack.lastIndex) },
                    onOpenAiKeys = { push(StudioRoute.AiKeys) },
                    onOpenRuntime = { push(StudioRoute.RuntimeSettings) },
                    onOpenExtensions = { push(StudioRoute.Extensions) },
                )

                is StudioRoute.Chat -> ChatScreen(
                    onOpenBoard = { push(StudioRoute.Board(stickyWorkspace.orEmpty())) },
                    onNavigateToExtensions = { push(StudioRoute.Extensions) },
                    onOpenSettings = { push(StudioRoute.Settings) },
                )

                is StudioRoute.Board -> ProjectBoardScreen(
                    workspaceName = route.name,
                    onBack = { if (stack.size > 1) stack.removeAt(stack.lastIndex) },
                    onNavigateToVoice = { push(StudioRoute.Voice(route.name)) },
                    onNavigateToAgent = {
                        if (route.name.isNotBlank()) openWorkspace(route.name)
                    },
                )

                is StudioRoute.Voice -> VoiceoverScreen(
                    targetWorkspace = route.name,
                    onBack = { if (stack.size > 1) stack.removeAt(stack.lastIndex) },
                )

                is StudioRoute.AiKeys -> SettingsAiKeysScreen(
                    onBack = { if (stack.size > 1) stack.removeAt(stack.lastIndex) },
                )

                is StudioRoute.RuntimeSettings -> SettingsRuntimeScreen(
                    onBack = { if (stack.size > 1) stack.removeAt(stack.lastIndex) },
                )

                is StudioRoute.Extensions -> ExtensionsScreen(
                    onMenuClick = { if (stack.size > 1) stack.removeAt(stack.lastIndex) },
                )
            }
        }

        if (showBottomBar) {
            StudioBottomBar(
                activeTab = when (route) {
                    is StudioRoute.Gallery -> StudioTab.GALLERY
                    is StudioRoute.Workspace, is StudioRoute.WorkspaceList -> StudioTab.WORKSPACE
                    else -> StudioTab.HOME
                },
                onSelectTab = { selectTab(it) },
            )
        }
    }

    // Menjaga preferensi runtime tetap sinkron dengan status berhenti manual.
    LaunchedEffect(Unit) {
        StudioSettings.initialize(context)
    }
}

@Composable
private fun StudioBottomBar(
    activeTab: StudioTab,
    onSelectTab: (StudioTab) -> Unit,
) {
    val colors = StudioPalette.current
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(colors.bg)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(1.dp)
                .background(colors.border)
        )

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .height(58.dp)
                .padding(horizontal = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceEvenly
        ) {
            StudioTab.entries.forEach { item ->
                val isActive = activeTab == item
                val tint = if (isActive) colors.textPrimary else colors.textMuted

                Column(
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(10.dp))
                        .clickable { onSelectTab(item) }
                        .padding(vertical = 6.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(10.dp))
                            .background(if (isActive) colors.pill else colors.bg)
                            .padding(horizontal = 14.dp, vertical = 3.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = item.icon,
                            contentDescription = item.title,
                            tint = tint,
                            modifier = Modifier.size(20.dp)
                        )
                    }
                    Text(
                        text = item.title,
                        fontSize = 11.sp,
                        fontWeight = if (isActive) FontWeight.SemiBold else FontWeight.Normal,
                        color = tint
                    )
                }
            }
        }
    }
}

@Composable
fun StudioPlaceholderNote(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        fontSize = 12.sp,
        color = TextMuted,
        modifier = modifier
    )
}

@Composable
fun StudioEmptyTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        fontSize = 15.sp,
        fontWeight = FontWeight.Medium,
        color = TextPrimary,
        modifier = modifier
    )
}
