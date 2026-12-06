package com.contentstudio.app.ui.screens.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.runtime.LinuxRuntimeManager
import com.contentstudio.app.runtime.StockMediaConfig
import com.contentstudio.app.ui.components.StudioSmallButton
import com.contentstudio.app.ui.theme.StudioPalette
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
fun SettingsMediaSection() {
    val colors = StudioPalette.current
    val scope = rememberCoroutineScope()
    var config by remember { mutableStateOf<StockMediaConfig?>(null) }
    var pexelsKey by remember { mutableStateOf("") }
    var pixabayKey by remember { mutableStateOf("") }
    var isLoading by remember { mutableStateOf(true) }
    var isSaving by remember { mutableStateOf(false) }
    var isUpdatingYtdlp by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var message by remember { mutableStateOf<String?>(null) }

    suspend fun refreshConfig() {
        val latest = withContext(Dispatchers.IO) { LinuxRuntimeManager.getMediaConfig() }
        config = latest
        error = latest?.error
        if (latest == null) error = "Tidak dapat membaca konfigurasi media dari bridge."
    }

    LaunchedEffect(Unit) {
        isLoading = true
        refreshConfig()
        isLoading = false
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(colors.surface, RoundedCornerShape(10.dp))
            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(9.dp)
    ) {
        Text("MEDIA PROVIDERS GRATIS", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = colors.textPrimary)
        Text(
            "Wikimedia dapat dipakai tanpa key. Pexels dan Pixabay menyediakan kuota gratis opsional. Key disimpan di penyimpanan privat aplikasi dan tidak ditampilkan kembali.",
            fontSize = 10.sp,
            color = colors.textSecondary
        )

        if (isLoading) {
            Text("Memuat status provider...", fontSize = 10.sp, color = colors.textSecondary)
        } else {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Pexels: ${if (config?.pexelsConfigured == true) "terkonfigurasi" else "belum diatur"}", fontSize = 10.sp, color = colors.textSecondary)
                Text("Pixabay: ${if (config?.pixabayConfigured == true) "terkonfigurasi" else "belum diatur"}", fontSize = 10.sp, color = colors.textSecondary)
            }
        }

        OutlinedTextField(
            value = pexelsKey,
            onValueChange = { pexelsKey = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Pexels API key") },
            placeholder = { Text("Kosongkan untuk mempertahankan key tersimpan") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            enabled = !isSaving,
            colors = OutlinedTextFieldDefaults.colors(
                focusedTextColor = colors.textPrimary,
                unfocusedTextColor = colors.textPrimary,
                focusedBorderColor = colors.accent,
                unfocusedBorderColor = colors.border,
                focusedLabelColor = colors.accent,
                unfocusedLabelColor = colors.textSecondary,
                cursorColor = colors.accent,
            )
        )
        OutlinedTextField(
            value = pixabayKey,
            onValueChange = { pixabayKey = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Pixabay API key") },
            placeholder = { Text("Kosongkan untuk mempertahankan key tersimpan") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            enabled = !isSaving,
            colors = OutlinedTextFieldDefaults.colors(
                focusedTextColor = colors.textPrimary,
                unfocusedTextColor = colors.textPrimary,
                focusedBorderColor = colors.accent,
                unfocusedBorderColor = colors.border,
                focusedLabelColor = colors.accent,
                unfocusedLabelColor = colors.textSecondary,
                cursorColor = colors.accent,
            )
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StudioSmallButton(
                text = if (isSaving) "Menyimpan..." else "Simpan key",
                onClick = {
                    if (!isSaving) {
                        isSaving = true
                        error = null
                        message = null
                        scope.launch {
                            val result = withContext(Dispatchers.IO) {
                                LinuxRuntimeManager.saveMediaConfigDetailed(pexelsKey, pixabayKey)
                            }
                            isSaving = false
                            if (result.success) {
                                pexelsKey = ""
                                pixabayKey = ""
                                refreshConfig()
                                message = "Konfigurasi provider media tersimpan."
                            } else {
                                error = result.error ?: "Gagal menyimpan konfigurasi media."
                            }
                        }
                    }
                },
                height = 34.dp
            )
            StudioSmallButton(
                text = "Hapus key",
                onClick = {
                    if (!isSaving) {
                        isSaving = true
                        error = null
                        scope.launch {
                            val result = withContext(Dispatchers.IO) {
                                LinuxRuntimeManager.saveMediaConfigDetailed(
                                    pexelsKey = "",
                                    pixabayKey = "",
                                    clearPexels = true,
                                    clearPixabay = true,
                                )
                            }
                            isSaving = false
                            if (result.success) {
                                pexelsKey = ""
                                pixabayKey = ""
                                refreshConfig()
                                message = "Key Pexels dan Pixabay dihapus."
                            } else {
                                error = result.error ?: "Gagal menghapus key."
                            }
                        }
                    }
                },
                height = 34.dp
            )
        }

        Text("YT-DLP", fontSize = 11.sp, fontWeight = FontWeight.SemiBold, color = colors.textPrimary)
        Text(
            if (config?.ytdlpReady == true) "yt-dlp siap digunakan untuk pencarian dan unduhan video."
            else "yt-dlp belum terpasang. Pemasangan hanya berjalan saat diminta dan checksum SHA-256 diverifikasi.",
            fontSize = 10.sp,
            color = colors.textSecondary
        )
        StudioSmallButton(
            text = if (isUpdatingYtdlp) "Memasang / memperbarui..." else "Pasang / perbarui yt-dlp",
            onClick = {
                if (!isUpdatingYtdlp) {
                    isUpdatingYtdlp = true
                    error = null
                    scope.launch {
                        val result = withContext(Dispatchers.IO) { LinuxRuntimeManager.updateYtdlpDetailed() }
                        isUpdatingYtdlp = false
                        if (result.success) {
                            refreshConfig()
                            message = "yt-dlp berhasil diverifikasi dan dipasang."
                        } else {
                            error = result.error ?: "Pemasangan yt-dlp gagal."
                        }
                    }
                }
            },
            height = 34.dp
        )

        if (message != null) Text(message.orEmpty(), fontSize = 10.sp, color = colors.successText)
        if (error != null) Text(error.orEmpty(), fontSize = 10.sp, color = colors.dangerText)
    }
}
