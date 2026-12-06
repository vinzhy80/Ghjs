package com.contentstudio.app.ui.screens.home

import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.ArrowUpward
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.ChatController
import com.contentstudio.app.runtime.LinuxRuntimeManager
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.theme.StudioPalette

private enum class HomeSheet { RESEARCH, AUTO }

@Composable
fun HomeScreen(
    modifier: Modifier = Modifier,
    onOpenSettings: () -> Unit,
    onSendPrompt: (String) -> Unit,
    onOpenWorkspace: (String) -> Unit,
) {
    val context = LocalContext.current
    val colors = StudioPalette.current

    var prompt by remember { mutableStateOf("") }
    var sheet by remember { mutableStateOf<HomeSheet?>(null) }
    var attachmentBusy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    val researchMode by StudioSettings.researchMode.collectAsState()
    val autoMode by StudioSettings.autoMode.collectAsState()
    val attachments by ChatController.pendingAttachments.collectAsState()
    val workspaces by StudioRepository.workspaces.collectAsState()
    val workspaceError by StudioRepository.workspaceError.collectAsState()

    val pickAttachment = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            if (attachmentBusy) {
                Toast.makeText(context, "Lampiran lain sedang diproses", Toast.LENGTH_SHORT).show()
            } else {
                scope.launch {
                    attachmentBusy = true
                    val localPath = withContext(Dispatchers.IO) {
                        runCatching {
                            runCatching {
                                LinuxRuntimeManager.uploadHubAttachment(context, uri)
                            }.getOrNull()?.takeIf { it.isNotBlank() }
                                ?: LinuxRuntimeManager.copyUriToAttachmentCache(context, uri)
                        }.getOrNull()
                    }
                    if (!localPath.isNullOrBlank()) {
                        ChatController.addAttachment(localPath)
                        Toast.makeText(context, "Lampiran berhasil ditambahkan", Toast.LENGTH_SHORT).show()
                    } else {
                        Toast.makeText(context, "Gagal menambahkan lampiran. Periksa format dan ukuran file (maks. 25 MB).", Toast.LENGTH_LONG).show()
                    }
                    attachmentBusy = false
                }
            }
        }
    }

    LaunchedEffect(Unit) {
        runCatching { StudioRepository.refreshWorkspaces() }
    }

    fun submit() {
        val text = prompt.trim()
        if (text.isEmpty()) {
            Toast.makeText(context, "Tulis ide atau instruksi dulu", Toast.LENGTH_SHORT).show()
            return
        }
        prompt = ""
        onSendPrompt(text)
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(colors.bg)
            .statusBarsPadding()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(54.dp)
                .padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Spacer(modifier = Modifier.weight(1f))
            IconButton(onClick = onOpenSettings) {
                Icon(
                    imageVector = Icons.Outlined.Settings,
                    contentDescription = "Pengaturan",
                    tint = colors.textPrimary
                )
            }
        }

        workspaceError?.let { message ->
            Text(
                text = "Workspace tidak dapat dimuat: $message",
                color = colors.dangerText,
                fontSize = 11.sp,
                modifier = Modifier.padding(horizontal = 18.dp, vertical = 4.dp)
            )
        }

        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .padding(horizontal = 18.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                StudioMarkIcon(tint = colors.textPrimary)

                Spacer(modifier = Modifier.height(26.dp))

                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(14.dp))
                        .background(colors.surface)
                        .border(1.dp, colors.border, RoundedCornerShape(14.dp))
                        .padding(12.dp)
                ) {
                    BasicTextField(
                        value = prompt,
                        onValueChange = { prompt = it },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(84.dp),
                        textStyle = TextStyle(
                            color = colors.textPrimary,
                            fontSize = 14.sp,
                            fontFamily = FontFamily.SansSerif
                        ),
                        cursorBrush = SolidColor(colors.textPrimary),
                        decorationBox = { inner ->
                            Box(modifier = Modifier.fillMaxSize()) {
                                if (prompt.isEmpty()) {
                                    Text(
                                        text = "Mulai dari ide, referensi, atau tautan",
                                        fontSize = 14.sp,
                                        color = colors.textMuted
                                    )
                                }
                                inner()
                            }
                        }
                    )

                    if (attachments.isNotEmpty()) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(top = 6.dp),
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            attachments.take(3).forEach { item ->
                                HomeAttachmentChip(
                                    label = item.substringAfterLast('/').take(14),
                                    onRemove = { ChatController.removeAttachment(item) }
                                )
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(10.dp))

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(32.dp)
                                .clip(RoundedCornerShape(10.dp))
                                .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                                .clickable(enabled = !attachmentBusy) { pickAttachment.launch(arrayOf("image/*", "video/*")) },
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Add,
                                contentDescription = "Lampiran",
                                tint = colors.textSecondary,
                                modifier = Modifier.size(18.dp)
                            )
                        }

                        HomePill(
                            label = researchMode,
                            trailingChevron = true,
                            onClick = { sheet = HomeSheet.RESEARCH }
                        )

                        Spacer(modifier = Modifier.weight(1f))

                        HomePill(
                            label = autoMode,
                            trailingChevron = true,
                            onClick = { sheet = HomeSheet.AUTO }
                        )

                        Box(
                            modifier = Modifier
                                .size(32.dp)
                                .clip(RoundedCornerShape(10.dp))
                                .background(if (prompt.isBlank()) colors.pill else colors.action)
                                .clickable { submit() },
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.ArrowUpward,
                                contentDescription = "Kirim",
                                tint = if (prompt.isBlank()) colors.textMuted else colors.onAction,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    }
                }
            }
        }
    }

    when (sheet) {
        HomeSheet.RESEARCH -> ResearchModeSheet(
            current = researchMode,
            workspaces = workspaces,
            onSelectMode = {
                StudioSettings.setResearchMode(it)
                sheet = null
            },
            onOpenWorkspace = {
                sheet = null
                onOpenWorkspace(it)
            },
            onDismiss = { sheet = null }
        )

        HomeSheet.AUTO -> AutoModeSheet(
            current = autoMode,
            onSelect = {
                StudioSettings.setAutoMode(it)
                sheet = null
            },
            onDismiss = { sheet = null }
        )

        null -> Unit
    }
}

@Composable
private fun HomeAttachmentChip(label: String, onRemove: () -> Unit) {
    val colors = StudioPalette.current
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(colors.pill)
            .border(1.dp, colors.border, RoundedCornerShape(8.dp))
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Text(text = label, fontSize = 11.sp, color = colors.textSecondary, maxLines = 1)
        Text(
            text = "×",
            fontSize = 12.sp,
            color = colors.textMuted,
            modifier = Modifier.clickable { onRemove() }
        )
    }
}

@Composable
private fun HomePill(
    label: String,
    trailingChevron: Boolean,
    onClick: () -> Unit,
) {
    val colors = StudioPalette.current
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(10.dp))
            .background(colors.pill)
            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
            .clickable { onClick() }
            .padding(horizontal = 10.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Text(
            text = label,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textPrimary,
            maxLines = 1
        )
        if (trailingChevron) {
            Text(text = "v", fontSize = 9.sp, color = colors.textMuted)
        }
    }
}

/** Ikon vektor minimalis ContentStudio: bingkai komposisi mono-adaptif. */
@Composable
fun StudioMarkIcon(
    modifier: Modifier = Modifier,
    tint: Color,
) {
    Canvas(modifier = modifier.size(54.dp)) {
        val stroke = 2.2.dp.toPx()
        val outerInset = stroke / 2f
        drawRoundRect(
            color = tint,
            topLeft = Offset(outerInset, outerInset),
            size = Size(size.width - stroke, size.height - stroke),
            cornerRadius = CornerRadius(15.dp.toPx(), 15.dp.toPx()),
            style = Stroke(width = stroke)
        )

        val innerPad = size.width * 0.28f
        drawRoundRect(
            color = tint,
            topLeft = Offset(innerPad, innerPad),
            size = Size(size.width - innerPad * 2f, size.height - innerPad * 2f),
            cornerRadius = CornerRadius(5.dp.toPx(), 5.dp.toPx()),
            style = Stroke(width = stroke * 0.7f)
        )

        drawLine(
            color = tint,
            start = Offset(size.width * 0.36f, size.height * 0.64f),
            end = Offset(size.width * 0.64f, size.height * 0.36f),
            strokeWidth = stroke
        )
    }
}
