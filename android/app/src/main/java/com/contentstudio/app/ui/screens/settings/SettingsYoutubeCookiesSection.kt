package com.contentstudio.app.ui.screens.settings

import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.runtime.YtDlpCookieStore
import com.contentstudio.app.ui.theme.StudioDangerButton
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.StudioSecondaryButton
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
fun SettingsYoutubeCookiesSection() {
    val context = LocalContext.current
    val colors = StudioPalette.current
    val scope = rememberCoroutineScope()
    var configured by remember { mutableStateOf(YtDlpCookieStore.hasCookies(context)) }
    var busy by remember { mutableStateOf(false) }
    var expanded by remember { mutableStateOf(false) }

    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument(),
    ) { uri ->
        if (uri != null && !busy) {
            busy = true
            scope.launch {
                val result = withContext(Dispatchers.IO) {
                    runCatching { YtDlpCookieStore.importFromUri(context, uri) }
                }
                busy = false
                result.onSuccess { count ->
                    configured = true
                    Toast.makeText(context, "$count cookies YouTube disimpan secara privat.", Toast.LENGTH_LONG).show()
                }.onFailure { error ->
                    Toast.makeText(
                        context,
                        error.message ?: "Impor cookies YouTube gagal.",
                        Toast.LENGTH_LONG,
                    ).show()
                }
            }
        }
    }

    SettingsSectionCard(
        title = "Akses YouTube (opsional)",
        subtitle = if (configured) "Cookies akun tersimpan di storage privat aplikasi" else "YouTube dapat membatasi pencarian anonim",
        expanded = expanded,
        onToggle = { expanded = !expanded },
    ) {
        Text(
            text = "Impor cookies.txt format Netscape yang diekspor dari browser milik Anda. yt-dlp menggunakannya hanya untuk permintaan YouTube. File disimpan di sandbox aplikasi dengan izin 0600, tidak ditampilkan di log, dan tidak disinkronkan ke layanan lain. Cookies bersifat sensitif; hapus ketika tidak diperlukan.",
            fontFamily = FontFamily.SansSerif,
            fontSize = 11.sp,
            color = colors.textSecondary,
        )
        Text(
            text = if (configured) "Status: tersedia" else "Status: belum diimpor (mode anonim)",
            fontFamily = FontFamily.SansSerif,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textPrimary,
        )
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            StudioSecondaryButton(
                text = if (busy) "MEMPROSES..." else "IMPOR COOKIES.TXT",
                onClick = { picker.launch(arrayOf("text/*", "application/octet-stream")) },
                modifier = Modifier.weight(1f),
                enabled = !busy,
            )
            StudioDangerButton(
                text = "HAPUS",
                onClick = {
                    busy = true
                    scope.launch {
                        val removed = withContext(Dispatchers.IO) { YtDlpCookieStore.remove(context) }
                        busy = false
                        configured = !removed
                        Toast.makeText(
                            context,
                            if (removed) "Cookies YouTube dihapus." else "Cookies tidak dapat dihapus.",
                            Toast.LENGTH_SHORT,
                        ).show()
                    }
                },
                modifier = Modifier.weight(0.7f),
                enabled = configured && !busy,
            )
        }
    }
}
