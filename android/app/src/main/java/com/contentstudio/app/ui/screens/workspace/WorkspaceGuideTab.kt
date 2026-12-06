package com.contentstudio.app.ui.screens.workspace

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.platform.LocalContext
import com.contentstudio.app.runtime.LinuxRuntimeManager
import com.contentstudio.app.data.StudioGuide
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.ui.theme.StudioPalette
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

@Composable
fun WorkspaceGuideTab(workspaceName: String, modifier: Modifier = Modifier) {
    val colors = StudioPalette.current
    val context = LocalContext.current
    var guide by remember(workspaceName) { mutableStateOf(StudioSettings.loadGuide(workspaceName)) }
    var openBlock by remember(workspaceName) { mutableIntStateOf(0) }
    val saveMutex = remember(workspaceName) { Mutex() }
    var saveStatus by remember(workspaceName) { mutableStateOf("Menunggu perubahan") }
    var saveError by remember(workspaceName) { mutableStateOf<String?>(null) }

    fun update(next: StudioGuide) {
        guide = next
    }

    LaunchedEffect(workspaceName, guide) {
        delay(500)
        saveStatus = "Menyimpan panduan..."
        saveMutex.withLock {
            val snapshot = guide
            val result = withContext(Dispatchers.IO) {
                runCatching { LinuxRuntimeManager.saveWorkspaceGuide(context, workspaceName, snapshot) }
            }
            if (result.isSuccess) {
                StudioSettings.saveGuide(workspaceName, snapshot)
                saveError = null
                saveStatus = "Panduan tersimpan"
            } else {
                saveError = result.exceptionOrNull()?.message ?: "Gagal menyimpan panduan workspace"
                saveStatus = "Gagal menyimpan"
            }
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp)
            .padding(bottom = 20.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Text(
            text = saveError ?: saveStatus,
            color = if (saveError != null) Color(0xFFFF8A80) else Color(0xFF9AA0A6),
            fontSize = 11.sp
        )
        GuideBlockCard(
            title = "Panduan Workspace",
            subtitle = "Niche, audiens, format, narasi, larangan",
            expanded = openBlock == 0,
            onToggle = { openBlock = if (openBlock == 0) -1 else 0 },
        ) {
            GuideField(
                label = "Niche",
                value = guide.niche,
                placeholder = "mis. eksperimen sains rumahan",
                onValueChange = { update(guide.copy(niche = it)) },
            )
            GuideField(
                label = "Target audiens",
                value = guide.audience,
                placeholder = "mis. dewasa muda 18–30, suka eksperimen",
                onValueChange = { update(guide.copy(audience = it)) },
            )
            GuideField(
                label = "Format & rasio",
                value = guide.format,
                placeholder = "mis. short 9:16, 30–45 detik",
                onValueChange = { update(guide.copy(format = it)) },
            )
            GuideField(
                label = "Gaya narasi",
                value = guide.narration,
                placeholder = "mis. santai, langsung, tanpa basa-basi",
                onValueChange = { update(guide.copy(narration = it)) },
            )
            GuideField(
                label = "Larangan",
                value = guide.banned,
                placeholder = "mis. tanpa klikbait, tanpa emoji",
                onValueChange = { update(guide.copy(banned = it)) },
            )
        }

        GuideBlockCard(
            title = "Referensi Gaya",
            subtitle = "Anchor Reference Lock: patokan visual & audio",
            expanded = openBlock == 1,
            onToggle = { openBlock = if (openBlock == 1) -1 else 1 },
        ) {
            GuideField(
                label = "Catatan referensi",
                value = guide.referenceNotes,
                placeholder = "Apa yang dikunci dari referensi: pacing, ritme, transisi",
                onValueChange = { update(guide.copy(referenceNotes = it)) },
            )
            GuideField(
                label = "Aset patokan",
                value = guide.referenceAssets,
                placeholder = "mis. 3 frame warna, BGM 90 bpm, LUT hangat",
                onValueChange = { update(guide.copy(referenceAssets = it)) },
            )
        }

        GuideBlockCard(
            title = "Aset & Preset Agen",
            subtitle = "Tool, pipeline, dan preset khusus workspace",
            expanded = openBlock == 2,
            onToggle = { openBlock = if (openBlock == 2) -1 else 2 },
        ) {
            GuideField(
                label = "Preset agen & pipeline",
                value = guide.agentPresets,
                placeholder = "mis. voiceover Ardi + median, BGM 0.18, render 1080p",
                onValueChange = { update(guide.copy(agentPresets = it)) },
            )
        }

        Text(
            text = "Tersimpan otomatis untuk workspace ${workspaceName.ifBlank { "ini" }}.",
            fontFamily = FontFamily.SansSerif,
            fontSize = 11.sp,
            color = colors.textMuted
        )
    }
}

@Composable
private fun GuideBlockCard(
    title: String,
    subtitle: String,
    expanded: Boolean,
    onToggle: () -> Unit,
    content: @Composable () -> Unit,
) {
    val colors = StudioPalette.current
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(12.dp))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clickable { onToggle() }
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = title,
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.textPrimary
                )
                Text(
                    text = subtitle,
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 11.sp,
                    color = colors.textSecondary
                )
            }
            Text(
                text = if (expanded) "^" else "v",
                fontSize = 11.sp,
                color = colors.textMuted
            )
        }

        if (expanded) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(start = 14.dp, end = 14.dp, bottom = 14.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                content()
            }
        }
    }
}

@Composable
private fun GuideField(
    label: String,
    value: String,
    placeholder: String,
    onValueChange: (String) -> Unit,
) {
    val colors = StudioPalette.current
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(
            text = label,
            fontFamily = FontFamily.SansSerif,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textSecondary
        )
        BasicTextField(
            value = value,
            onValueChange = onValueChange,
            minLines = 2,
            maxLines = 5,
            textStyle = TextStyle(
                color = colors.textPrimary,
                fontSize = 13.sp,
                fontFamily = FontFamily.SansSerif
            ),
            cursorBrush = SolidColor(colors.textPrimary),
            modifier = Modifier.fillMaxWidth(),
            decorationBox = { inner ->
                androidx.compose.foundation.layout.Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(colors.pill)
                        .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                        .padding(horizontal = 10.dp, vertical = 8.dp)
                ) {
                    if (value.isEmpty()) {
                        Text(
                            text = placeholder,
                            fontSize = 12.sp,
                            color = colors.textMuted
                        )
                    }
                    inner()
                }
            }
        )
    }
}
