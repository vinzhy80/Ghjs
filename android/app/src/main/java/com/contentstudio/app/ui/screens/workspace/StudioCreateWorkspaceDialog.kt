package com.contentstudio.app.ui.screens.workspace

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.theme.StudioPalette
import com.contentstudio.app.ui.theme.StudioPrimaryButton
import com.contentstudio.app.ui.theme.StudioSmallButton
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Dialog pembuatan workspace/proyek yang benar-benar memanggil engine lokal. */
@Composable
fun StudioCreateWorkspaceDialog(
    title: String,
    onDismiss: () -> Unit,
    onCreated: (String) -> Unit,
) {
    val colors = StudioPalette.current
    val scope = rememberCoroutineScope()

    var name by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    fun submit() {
        val clean = name.trim()
        if (clean.isEmpty()) {
            error = "Nama workspace wajib diisi"
            return
        }
        if (busy) return
        busy = true
        error = null
        scope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching { StudioRepository.createWorkspace(clean) }.getOrNull()
            }
            busy = false
            val canonicalName = result
                ?.optJSONObject("workspace")
                ?.optString("name")
                ?.trim()
                .orEmpty()
            val failed = result == null ||
                result.optString("status") == "error" ||
                canonicalName.isBlank()
            if (failed) {
                error = result?.optString("error")?.takeIf { it.isNotBlank() }
                    ?: "Bridge tidak mengembalikan nama workspace yang valid. Coba muat ulang daftar workspace."
            } else {
                onCreated(canonicalName)
            }
        }
    }

    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        containerColor = colors.surface,
        title = {
            Text(
                text = title,
                fontFamily = FontFamily.SansSerif,
                fontSize = 16.sp,
                fontWeight = FontWeight.SemiBold,
                color = colors.textPrimary
            )
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                BasicTextField(
                    value = name,
                    onValueChange = {
                        name = it
                        error = null
                    },
                    singleLine = true,
                    textStyle = TextStyle(
                        color = colors.textPrimary,
                        fontSize = 14.sp,
                        fontFamily = FontFamily.SansSerif
                    ),
                    cursorBrush = SolidColor(colors.textPrimary),
                    modifier = Modifier.fillMaxWidth(),
                    decorationBox = { inner ->
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(colors.pill)
                                .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                                .padding(horizontal = 12.dp, vertical = 11.dp)
                        ) {
                            if (name.isEmpty()) {
                                Text(
                                    text = "Nama workspace baru",
                                    fontSize = 13.sp,
                                    color = colors.textMuted
                                )
                            }
                            inner()
                        }
                    }
                )
                Text(
                    text = "Contoh: resep-30-detik atau review-gadget",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 11.sp,
                    color = colors.textMuted
                )
                if (busy) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(2.dp)
                            .clip(RoundedCornerShape(2.dp))
                            .background(colors.border)
                    )
                }
                if (error != null) {
                    Text(
                        text = error.orEmpty(),
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 12.sp,
                        color = colors.dangerText
                    )
                }
            }
        },
        confirmButton = {
            StudioPrimaryButton(
                text = if (busy) "MEMBUAT..." else "BUAT",
                onClick = { submit() },
                enabled = !busy
            )
        },
        dismissButton = {
            StudioSmallButton(
                text = "BATAL",
                onClick = onDismiss,
                enabled = !busy
            )
        }
    )
}
