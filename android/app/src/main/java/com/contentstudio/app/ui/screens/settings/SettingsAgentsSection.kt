package com.contentstudio.app.ui.screens.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.ui.theme.StudioPalette

@Composable
fun SettingsAgentsSection(onOpenExtensions: () -> Unit) {
    val colors = StudioPalette.current
    val confirmSensitive by StudioSettings.confirmSensitive.collectAsState()
    var expanded by remember { mutableStateOf(false) }

    SettingsSectionCard(
        title = "Agen, Skill & MCP",
        subtitle = if (confirmSensitive) "Konfirmasi aksi sensitif aktif" else "Aksi sensitif berjalan otomatis",
        expanded = expanded,
        onToggle = { expanded = !expanded },
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 2.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(2.dp)
            ) {
                Text(
                    text = "Konfirmasi aksi sensitif",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    color = colors.textPrimary
                )
                Text(
                    text = "Minta izin sebelum render, hapus aset, atau publikasi.",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 11.sp,
                    color = colors.textSecondary
                )
            }
            Switch(
                checked = confirmSensitive,
                onCheckedChange = { StudioSettings.setConfirmSensitive(it) }
            )
        }

        SettingsNavRow(
            label = "Skills & MCP",
            subtitle = "Daftar tool aktif dan izinnya",
            onClick = onOpenExtensions,
        )
    }
}
