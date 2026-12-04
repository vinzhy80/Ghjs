package com.contentstudio.app.ui.components

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.StudioPrimaryButton
import com.contentstudio.app.ui.theme.StudioSecondaryButton
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Dialog login headless provider CLI (Antigravity):
 * 1. Buka link OAuth Google dari backend (Intent.ACTION_VIEW) atau salin link.
 * 2. Tempel kode otorisasi, kirim ke stdin proses login yang tetap hidup.
 * 3. Saat login sukses, dialog ditutup dan status provider diperbarui.
 */
@Composable
fun StudioProviderLoginDialog(
    provider: String,
    providerLabel: String,
    onDismiss: () -> Unit,
    onConnected: () -> Unit = {},
) {
    val colors = StudioPalette.current
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    val scope = rememberCoroutineScope()

    var authUrl by remember { mutableStateOf("") }
    var phase by remember { mutableStateOf("starting") }
    var statusText by remember { mutableStateOf("Membuka sesi login headless...") }
    var codeInput by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }

    fun openUrl(url: String) {
        if (url.isBlank()) return
        runCatching {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        }
    }

    LaunchedEffect(provider) {
        val res = withContext(Dispatchers.IO) { StudioRepository.loginProvider(provider) }
        val state = res.optString("state", "")
        authUrl = res.optString("url", "")
        when {
            res.optBoolean("authenticated", false) || state == "success" -> {
                phase = "success"
                statusText = "$providerLabel sudah terhubung."
            }
            authUrl.isNotBlank() -> {
                phase = "awaiting_code"
                statusText = "Buka link di browser, setujui login, lalu tempel kode otorisasi di bawah."
            }
            res.optBoolean("ok", false) -> {
                phase = "awaiting_code"
                statusText = "Sesi login aktif. Menunggu URL dari CLI..."
            }
            else -> {
                phase = "failed"
                statusText = res.optString("error", "Gagal membuka sesi login")
                    .ifBlank { "Gagal membuka sesi login" }
            }
        }
    }

    // Pantau sesi login yang tetap hidup; tutup otomatis saat kode diterima.
    LaunchedEffect(phase) {
        if (phase != "awaiting_code") return@LaunchedEffect
        var attempts = 0
        while (attempts < 40 && phase == "awaiting_code") {
            attempts += 1
            delay(3000)
            if (phase != "awaiting_code") break
            val st = withContext(Dispatchers.IO) { StudioRepository.getProviderLoginStatus(provider) }
            val url = st.optString("url", "")
            if (url.isNotBlank() && authUrl.isBlank()) authUrl = url
            when (st.optString("state", "")) {
                "success" -> {
                    phase = "success"
                    statusText = "Login berhasil. $providerLabel terhubung."
                }
                "failed" -> {
                    phase = "failed"
                    statusText = st.optString("detail", "Login gagal").ifBlank { "Login gagal" }
                }
                "timeout" -> {
                    phase = "failed"
                    statusText = "Waktu login habis. Tekan Login lagi."
                }
                "awaiting_code" -> statusText = "Menunggu kode otorisasi..."
            }
        }
        if (attempts >= 40 && phase == "awaiting_code") {
            statusText = "Sesi login belum selesai. Pastikan kode otorisasi sudah dikirim."
        }
    }

    LaunchedEffect(phase) {
        if (phase == "success") {
            delay(700)
            onConnected()
            onDismiss()
        }
    }

    fun submitCode() {
        val code = codeInput.trim()
        if (code.isEmpty() || busy) return
        busy = true
        statusText = "Mengirim kode otorisasi ke CLI..."
        scope.launch {
            val res = withContext(Dispatchers.IO) { StudioRepository.submitProviderLoginCode(provider, code) }
            busy = false
            codeInput = ""
            if (res.optBoolean("ok", false) || res.optString("state") == "success") {
                phase = "success"
                statusText = "Login berhasil. $providerLabel terhubung."
            } else {
                phase = "awaiting_code"
                statusText = res.optString("detail", res.optString("error", "Kode belum diterima"))
                    .ifBlank { "Kode belum diterima" }
            }
        }
    }

    Dialog(onDismissRequest = onDismiss) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(18.dp))
                .background(colors.surface)
                .border(1.dp, colors.border, RoundedCornerShape(18.dp))
                .padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                text = "Login $providerLabel",
                fontSize = 16.sp,
                fontWeight = FontWeight.SemiBold,
                color = colors.textPrimary
            )
            Text(
                text = statusText,
                fontSize = 12.sp,
                color = if (phase == "failed") colors.dangerText else colors.textSecondary
            )

            if (authUrl.isNotBlank()) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(colors.pill)
                        .padding(horizontal = 10.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = authUrl,
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = colors.textMuted,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StudioPrimaryButton(
                        text = "BUKA LINK LOGIN",
                        onClick = { openUrl(authUrl) },
                        modifier = Modifier.weight(1f),
                        height = 38.dp
                    )
                    StudioSecondaryButton(
                        text = "SALIN LINK",
                        onClick = { clipboard.setText(AnnotatedString(authUrl)) },
                        modifier = Modifier.weight(1f),
                        height = 38.dp
                    )
                }
            }

            if (phase != "success") {
                Text(
                    text = "Tempel kode otorisasi",
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                    color = colors.textPrimary
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(colors.pill)
                        .border(1.dp, colors.border, RoundedCornerShape(8.dp))
                        .padding(horizontal = 12.dp, vertical = 10.dp)
                ) {
                    BasicTextField(
                        value = codeInput,
                        onValueChange = { codeInput = it },
                        textStyle = TextStyle(
                            fontSize = 13.sp,
                            color = colors.textPrimary,
                            fontFamily = FontFamily.Monospace
                        ),
                        cursorBrush = SolidColor(colors.textPrimary),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        decorationBox = { inner ->
                            if (codeInput.isEmpty()) {
                                Text(
                                    text = "4/0A...",
                                    fontSize = 13.sp,
                                    color = colors.textMuted,
                                    fontFamily = FontFamily.Monospace
                                )
                            }
                            inner()
                        }
                    )
                }
                StudioPrimaryButton(
                    text = if (busy) "MENGIRIM..." else "KIRIM KODE",
                    onClick = { submitCode() },
                    enabled = !busy && codeInput.isNotBlank(),
                    modifier = Modifier.fillMaxWidth(),
                    height = 38.dp
                )
            }

            Spacer(modifier = Modifier.height(2.dp))

            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .clickable { onDismiss() }
                    .padding(vertical = 8.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = "Tutup",
                    fontSize = 12.sp,
                    color = colors.textMuted
                )
            }
        }
    }
}
