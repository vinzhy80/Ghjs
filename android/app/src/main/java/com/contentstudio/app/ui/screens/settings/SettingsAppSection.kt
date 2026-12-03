package com.contentstudio.app.ui.screens.settings

import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.ui.theme.StudioDangerButton
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.StudioThemeMode

@Composable
fun SettingsAppSection() {
    val colors = StudioPalette.current
    val context = LocalContext.current

    val themeMode by StudioSettings.themeMode.collectAsState()
    var expanded by remember { mutableStateOf(false) }
    var cacheSize by remember { mutableLongStateOf(0L) }

    if (cacheSize == 0L) {
        cacheSize = StudioSettings.cacheSizeBytes(context) + 1L
    }
    val displayCache = (cacheSize - 1L).coerceAtLeast(0L)

    SettingsSectionCard(
        title = "Aplikasi & Penyimpanan",
        subtitle = "${themeMode.label} · cache ${StudioSettings.formatBytes(displayCache)}",
        expanded = expanded,
        onToggle = {
            expanded = !expanded
            if (expanded) {
                cacheSize = StudioSettings.cacheSizeBytes(context) + 1L
            }
        },
    ) {
        Text(
            text = "Tema",
            fontFamily = FontFamily.SansSerif,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textSecondary
        )

        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            StudioThemeMode.entries.forEach { mode ->
                val selected = themeMode == mode
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (selected) colors.pill else colors.surface)
                        .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                        .clickable { StudioSettings.setThemeMode(mode) }
                        .padding(vertical = 9.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = mode.label,
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 11.sp,
                        fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
                        color = if (selected) colors.textPrimary else colors.textMuted,
                        maxLines = 2
                    )
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "Ukuran cache",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 13.sp,
                    color = colors.textPrimary
                )
                Text(
                    text = StudioSettings.formatBytes(displayCache),
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 11.sp,
                    color = colors.textSecondary
                )
            }
        }

        StudioDangerButton(
            text = "BERSIHKAN CACHE",
            onClick = {
                val freed = StudioSettings.clearCache(context)
                cacheSize = StudioSettings.cacheSizeBytes(context) + 1L
                Toast.makeText(
                    context,
                    "Cache dibersihkan: ${StudioSettings.formatBytes(freed)}",
                    Toast.LENGTH_SHORT
                ).show()
            },
            modifier = Modifier.fillMaxWidth()
        )
    }
}
