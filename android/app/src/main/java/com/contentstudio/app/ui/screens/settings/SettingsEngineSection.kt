package com.contentstudio.app.ui.screens.settings

import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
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
import android.content.Intent
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.LinuxRuntimeManager
import com.contentstudio.app.runtime.StudioForegroundService
import com.contentstudio.app.ui.theme.StudioDangerButton
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.StudioSecondaryButton

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsEngineSection(onOpenRuntime: () -> Unit) {
    val colors = StudioPalette.current
    val context = LocalContext.current

    val isRunning by LinuxRuntimeManager.isServerRunning.collectAsState()
    val logs by LinuxRuntimeManager.logs.collectAsState()

    var expanded by remember { mutableStateOf(false) }
    var showLogs by remember { mutableStateOf(false) }

    SettingsSectionCard(
        title = "Mesin Lokal",
        subtitle = if (isRunning) "Server berjalan · port ${LinuxRuntimeManager.BRIDGE_PORT}" else "Server terhenti",
        expanded = expanded,
        onToggle = { expanded = !expanded },
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .height(8.dp)
                    .fillMaxWidth(0.04f)
                    .clip(RoundedCornerShape(4.dp))
                    .background(if (isRunning) colors.successText else colors.textMuted)
            )
            Text(
                text = if (isRunning) "Bridge aktif di port ${LinuxRuntimeManager.BRIDGE_PORT}" else "Bridge tidak aktif",
                fontFamily = FontFamily.SansSerif,
                fontSize = 12.sp,
                color = colors.textSecondary
            )
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StudioSecondaryButton(
                text = "RESTART",
                onClick = {
                    StudioSettings.setRuntimeUserStopped(false)
                    StudioForegroundService.start(context)
                    LinuxRuntimeManager.restartServer(context)
                    Toast.makeText(context, "Menyalakan ulang server lokal", Toast.LENGTH_SHORT).show()
                },
                modifier = Modifier.weight(1f)
            )
            StudioDangerButton(
                text = "HENTIKAN",
                onClick = {
                    StudioSettings.setRuntimeUserStopped(true)
                    LinuxRuntimeManager.shutdownServerCleanly()
                    val stopIntent = Intent(context, StudioForegroundService::class.java).setAction(StudioForegroundService.ACTION_STOP)
                    context.startService(stopIntent)
                    Toast.makeText(context, "Server lokal dihentikan", Toast.LENGTH_SHORT).show()
                },
                modifier = Modifier.weight(1f)
            )
        }

        StudioSecondaryButton(
            text = "LIHAT LOG",
            onClick = { showLogs = true },
            modifier = Modifier.fillMaxWidth()
        )

        SettingsNavRow(
            label = "Runtime & Sistem",
            subtitle = "Detail bridge, OAuth, dan diagnostik",
            onClick = onOpenRuntime,
        )
    }

    if (showLogs) {
        ModalBottomSheet(
            onDismissRequest = { showLogs = false },
            containerColor = colors.surface,
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding()
                    .padding(horizontal = 18.dp)
                    .padding(bottom = 22.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = "Log mesin lokal",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.textPrimary
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(320.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(colors.bg)
                        .border(1.dp, colors.border, RoundedCornerShape(12.dp))
                        .verticalScroll(rememberScrollState())
                        .padding(12.dp)
                ) {
                    Text(
                        text = if (logs.isEmpty()) "Belum ada log." else logs.joinToString("\n"),
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = colors.textSecondary
                    )
                }
            }
        }
    }
}
