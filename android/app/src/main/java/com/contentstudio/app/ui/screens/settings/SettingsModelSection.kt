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
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.runtime.findVerifiedFreeModel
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
    var switchingProvider by remember { mutableStateOf("") }
    var providerStatusText by remember { mutableStateOf(mapOf<String, String>()) }
    var loginDialogProvider by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        runCatching { StudioRepository.refreshModels() }
    }

    LaunchedEffect(models.activeProvider) {
        if (models.activeProvider == "auto") {
            StudioSettings.setAutoMode("Auto")
        } else {
            provider = models.activeProvider
            StudioSettings.setAutoMode(models.activeProvider.replaceFirstChar { it.uppercase() })
        }
    }

    // Backend snapshot is the source of truth for the active provider.
    val isAuto = models.activeProvider == "auto"
    val providers = remember { StudioRepository.ALLOWED_PROVIDERS.filter { it != "auto" }.sorted() }

    fun selectAuto() {
        if (switchingProvider.isNotBlank()) return
        switchingProvider = "auto"
        scope.launch {
            val result = runCatching {
                StudioRepository.setActiveModel("auto", "smart-auto", models.effort)
            }.getOrNull()
            switchingProvider = ""
            if (result?.optString("status") == "ok") {
                StudioSettings.setAutoMode("Auto")
                providerStatusText = providerStatusText + ("auto" to "Auto Router aktif; hanya model gratis terverifikasi yang dapat dipilih.")
            } else {
                val detail = result?.optString("error").orEmpty()
                providerStatusText = providerStatusText + (
                    "auto" to detail.ifBlank { "Gagal mengaktifkan Auto Router. Provider aktif sebelumnya dipertahankan." }
                )
                runCatching { StudioRepository.refreshModels() }
            }
        }
    }

    fun selectProvider(id: String) {
        // Local provider selection controls which key form is shown. It is not
        // the active provider until the backend confirms a free model selection.
        provider = id
        if (switchingProvider.isNotBlank()) return

        val info = models.providers.firstOrNull { it.id == id }
        if (info?.isReady != true) {
            providerStatusText = providerStatusText + (
                id to "Provider belum siap. Tambahkan API key/login lalu tes koneksi sebelum mengaktifkannya."
            )
            return
        }

        val freeModel = findVerifiedFreeModel(id, models.verified)
        if (freeModel == null) {
            providerStatusText = providerStatusText + (
                id to "Tidak ada model free-tier yang terverifikasi. Provider berbayar/tidak diketahui tidak akan diaktifkan."
            )
            return
        }

        switchingProvider = id
        scope.launch {
            val result = runCatching {
                StudioRepository.setActiveModel(
                    provider = id,
                    model = freeModel.id,
                    effort = models.effort,
                )
            }.getOrNull()
            switchingProvider = ""
            if (result?.optString("status") == "ok") {
                StudioSettings.setAutoMode(id.replaceFirstChar { it.uppercase() })
                providerStatusText = providerStatusText + (
                    id to "Model gratis aktif: ${freeModel.label}"
                )
            } else {
                val detail = result?.optString("error").orEmpty()
                providerStatusText = providerStatusText + (
                    id to detail.ifBlank { "Gagal mengaktifkan model gratis. Provider aktif sebelumnya dipertahankan." }
                )
                runCatching { StudioRepository.refreshModels() }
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
            if (result?.optBoolean("ok") == true) {
                apiKey = ""
                status = "Tersimpan & terverifikasi"
                runCatching { StudioRepository.refreshModels() }
            } else {
                // Preserve the entered key on failure so the user can correct/retry it.
                status = result?.optString("error")
                    ?.takeIf { it.isNotBlank() }
                    ?: "Gagal menguji atau menyimpan API Key. Periksa koneksi dan coba lagi."
            }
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
                selectAuto()
            }
            ModeChip("Manual", !isAuto, Modifier.weight(1f)) {
                selectProvider(provider)
            }
        }

        providers.forEach { id ->
            val info = models.providers.firstOrNull { it.id == id }
            val configured = info?.isReady ?: models.configuredProviders.contains(id)
            val selected = !isAuto && models.activeProvider == id
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (selected) colors.pill else colors.surface)
                    .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                    .padding(horizontal = 12.dp, vertical = 10.dp)
            ) {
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
                        text = if (switchingProvider == id) "MENGAKTIFKAN..." else info?.statusLabel ?: if (configured) "Terhubung" else "Belum Ada Key",
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Medium,
                        color = if (configured) colors.successText else colors.textMuted
                    )
                }

                val freeModelCount = models.verified.count { it.provider == id && it.free }
                Text(
                    text = when {
                        id == "gemini" && freeModelCount > 0 ->
                            "$freeModelCount model kompatibel Free Tier · status billing project belum diverifikasi"
                        freeModelCount > 0 -> "$freeModelCount model gratis terverifikasi"
                        else -> "Tidak ada model gratis terverifikasi"
                    },
                    fontSize = 10.sp,
                    color = if (freeModelCount > 0 && id != "gemini") colors.successText else colors.textMuted,
                    modifier = Modifier.padding(top = 3.dp)
                )

                val billingNote = when (id) {
                    "gemini" -> "Status Free Tier Gemini ditentukan per project dan tidak dibuktikan oleh daftar model. Auto tidak memakai Gemini; pemilihan manual hanya setelah memastikan project Free Tier di AI Studio."
                    "openrouter" -> "Auto hanya memakai varian :free dengan bukti harga terbaru atau Free Router; batas pemakaian provider tetap berlaku."
                    "groq", "cerebras" -> "BYOK opsional. Tier akun tidak dapat dideteksi; pemilihan manual dapat dikenai biaya."
                    "custom" -> "Biaya endpoint pihak ketiga tidak dapat diverifikasi; tidak dipakai oleh Auto Router."
                    else -> ""
                }
                if (billingNote.isNotBlank()) {
                    Text(
                        text = billingNote,
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 10.sp,
                        color = colors.textMuted,
                        modifier = Modifier.padding(top = 4.dp)
                    )
                }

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
