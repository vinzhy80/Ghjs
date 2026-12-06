package com.contentstudio.app.ui.screens.settings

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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.ChatController
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.components.StudioProviderLoginDialog
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.StudioPrimaryButton
import com.contentstudio.app.ui.theme.StudioSecondaryButton
import kotlinx.coroutines.launch

@Composable
fun SettingsModelSection(onOpenAiKeys: () -> Unit) {
    val colors = StudioPalette.current
    val scope = rememberCoroutineScope()

    val models by StudioRepository.modelsState.collectAsState()
    val autoMode by StudioSettings.autoMode.collectAsState()

    var expanded by remember { mutableStateOf(true) }
    var provider by remember { mutableStateOf("gemini") }
    var apiKey by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf<String?>(null) }
    var testingProvider by remember { mutableStateOf("") }
    var providerStatusText by remember { mutableStateOf(mapOf<String, String>()) }
    var loginDialogProvider by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        runCatching { StudioRepository.refreshModels() }
    }

    val isAuto = autoMode == "Auto"
    val providers = remember { StudioRepository.ALLOWED_PROVIDERS.filter { it != "auto" }.sorted() }

    fun selectProvider(id: String) {
        provider = id
        if (!models.configuredProviders.contains(id)) {
            providerStatusText = providerStatusText + (id to "Provider belum dikonfigurasi. Tambahkan key lalu verifikasi model free-tier.")
            return
        }
        val freeModel = models.verified.firstOrNull { it.provider == id && it.free }
        if (freeModel == null) {
            providerStatusText = providerStatusText + (id to "Tidak ada model free-tier yang terverifikasi. Provider ini tidak diaktifkan oleh mode gratis.")
            return
        }
        scope.launch {
            val result = runCatching {
                StudioRepository.setActiveModel(provider = id, model = freeModel.id)
            }.getOrNull()
            if (result?.optString("status") == "ok") {
                StudioSettings.setAutoMode(id.replaceFirstChar { it.uppercase() })
                ChatController.setHubSelection(id, freeModel.id, models.effort)
                providerStatusText = providerStatusText + (id to "Model gratis aktif: ${freeModel.label}")
            } else {
                providerStatusText = providerStatusText + (id to "Gagal mengaktifkan model gratis. Periksa status API.")
            }
        }
    }

    fun testConnection(id: String) {
        if (testingProvider.isNotBlank()) return
        testingProvider = id
        providerStatusText = providerStatusText + (id to "Menguji koneksi...")
        scope.launch {
            val res = runCatching { StudioRepository.testProviderConnection(id) }.getOrNull()
            val authStatus = res?.optString("auth_status", "").orEmpty()
            val message = when {
                res == null -> "Gagal menguji. Pastikan mesin lokal aktif."
                authStatus == "connected" -> "Terhubung & terautentikasi"
                authStatus == "not_logged_in" -> "Belum login"
                authStatus == "unavailable" -> res.optString("detail", "Tidak tersedia")
                authStatus == "not_configured" -> res.optString("detail", "API Key belum valid")
                else -> res.optString("error", res.optString("detail", "Gagal diverifikasi"))
            }
            providerStatusText = providerStatusText + (id to message)
            testingProvider = ""
            runCatching { StudioRepository.refreshModels() }
        }
    }

    fun loginCli(id: String) {
        // Login headless: buka dialog untuk URL OAuth + tempel kode otorisasi.
        loginDialogProvider = id
        providerStatusText = providerStatusText + (id to "Membuka sesi login...")
    }

    fun saveKey() {
        val key = apiKey.trim()
        if (key.isEmpty()) {
            status = "API Key masih kosong"
            return
        }
        if (busy) return
        busy = true
        status = "Menguji API Key..."
        scope.launch {
            val result = runCatching { StudioRepository.testAndSaveProvider(provider, key) }.getOrNull()
            busy = false
            apiKey = ""
            status = when {
                result == null -> "Gagal menguji. Pastikan mesin lokal aktif."
                result.optBoolean("ok") -> "Tersimpan & terverifikasi"
                else -> result.optString("error").ifBlank { "API Key tidak valid" }
            }
            runCatching { StudioRepository.refreshModels() }
        }
    }

    SettingsSectionCard(
        title = "Model AI & API",
        subtitle = if (models.configuredProviders.isEmpty()) {
            "Belum ada API Key · mode $autoMode"
        } else {
            "${models.configuredProviders.size} provider · ${models.activeLabel}"
        },
        expanded = expanded,
        onToggle = { expanded = !expanded },
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            ModeChip("Auto", isAuto, Modifier.weight(1f)) {
                StudioSettings.setAutoMode("Auto")
                ChatController.setHubSelection("auto", "smart-auto", models.effort)
            }
            ModeChip("Manual", !isAuto, Modifier.weight(1f)) {
                selectProvider(provider)
            }
        }

        providers.forEach { id ->
            val info = models.providers.firstOrNull { it.id == id }
            val configured = info?.isReady ?: models.configuredProviders.contains(id)
            val selected = provider == id || (!isAuto && autoMode.equals(id, ignoreCase = true))
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (selected) colors.pill else colors.surface)
                    .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                    .padding(horizontal = 12.dp, vertical = 10.dp)
            ) {
                val freeModelCount = info?.models?.count { it.free } ?: models.verified.count { it.provider == id && it.free }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = id.replaceFirstChar { it.uppercase() },
                        modifier = Modifier
                            .weight(1f)
                            .clickable { selectProvider(id) },
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 13.sp,
                        color = colors.textPrimary
                    )
                    Text(
                        text = info?.statusLabel ?: if (configured) "Terhubung" else "Belum Ada Key",
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Medium,
                        color = if (configured) colors.successText else colors.textMuted
                    )
                }
                Text(
                    text = if (freeModelCount > 0) "$freeModelCount model free-tier terverifikasi" else "Tidak ada model gratis terverifikasi",
                    fontSize = 10.sp,
                    color = if (freeModelCount > 0) colors.successText else colors.textMuted,
                    modifier = Modifier.padding(top = 3.dp)
                )

                val isCli = info?.kind == "cli"
                Row(
                    modifier = Modifier.padding(top = 6.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    SettingsTinyAction(
                        label = if (testingProvider == id) "MENGUJI..." else "TES KONEKSI",
                        enabled = testingProvider.isBlank(),
                        onClick = { testConnection(id) }
                    )
                    if (isCli) {
                        SettingsTinyAction(
                            label = if (testingProvider == id) "MEMPROSES..." else "LOGIN",
                            enabled = testingProvider.isBlank(),
                            onClick = { loginCli(id) }
                        )
                    }
                }

                val detailText = providerStatusText[id].orEmpty()
                if (detailText.isNotBlank()) {
                    Text(
                        text = detailText,
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = colors.textSecondary,
                        modifier = Modifier.padding(top = 4.dp)
                    )
                } else if (!configured && info?.authDetail?.isNotBlank() == true) {
                    Text(
                        text = info?.authDetail.orEmpty(),
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = colors.textMuted,
                        modifier = Modifier.padding(top = 4.dp)
                    )
                }
            }
        }

        SettingsField(
            label = "API Key ${provider.replaceFirstChar { it.uppercase() }}",
            value = apiKey,
            onValueChange = {
                apiKey = it
                status = null
            },
            placeholder = if (busy) "Menguji..." else "Tempel API Key di sini",
            isSecret = true,
        )

        if (status != null) {
            Text(
                text = status.orEmpty(),
                fontFamily = FontFamily.SansSerif,
                fontSize = 11.sp,
                color = if (status == "Tersimpan & terverifikasi") colors.successText else colors.textSecondary
            )
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StudioPrimaryButton(
                text = if (busy) "MENGUJI..." else "TES & SIMPAN",
                onClick = { saveKey() },
                enabled = !busy,
                modifier = Modifier.weight(1f)
            )
            StudioSecondaryButton(
                text = "MODEL LENGKAP",
                onClick = onOpenAiKeys,
                modifier = Modifier.weight(1f)
            )
        }
    }

    if (loginDialogProvider.isNotBlank()) {
        val dialogProvider = loginDialogProvider
        StudioProviderLoginDialog(
            provider = dialogProvider,
            providerLabel = dialogProvider.replaceFirstChar { it.uppercase() },
            onDismiss = { loginDialogProvider = "" },
            onConnected = {
                providerStatusText = providerStatusText + (dialogProvider to "Terhubung & terautentikasi")
                scope.launch { runCatching { StudioRepository.refreshModels() } }
            },
        )
    }
}

@Composable
private fun SettingsTinyAction(
    label: String,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val colors = StudioPalette.current
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(colors.pill)
            .border(1.dp, colors.border, RoundedCornerShape(6.dp))
            .clickable(enabled = enabled) { onClick() }
            .padding(horizontal = 9.dp, vertical = 5.dp)
    ) {
        Text(
            text = label,
            fontFamily = FontFamily.Monospace,
            fontSize = 9.sp,
            fontWeight = FontWeight.Bold,
            color = if (enabled) colors.textPrimary else colors.textMuted
        )
    }
}

@Composable
private fun ModeChip(label: String, selected: Boolean, modifier: Modifier, onClick: () -> Unit) {
    val colors = StudioPalette.current
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .background(if (selected) colors.pill else colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
            .clickable { onClick() }
            .padding(vertical = 9.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = label,
            fontFamily = FontFamily.SansSerif,
            fontSize = 12.sp,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
            color = if (selected) colors.textPrimary else colors.textMuted
        )
    }
}
