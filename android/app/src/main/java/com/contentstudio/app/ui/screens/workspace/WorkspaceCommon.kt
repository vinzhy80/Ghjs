package com.contentstudio.app.ui.screens.workspace

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import android.content.Intent
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.GalleryFileItem
import com.contentstudio.app.runtime.LinuxRuntimeManager
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.theme.StudioPalette
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Tanggal ringkas dan aman untuk epoch detik maupun milidetik. */
fun formatStudioDate(value: Long): String {
    if (value <= 0L) return "Baru dibuat"
    val millis = if (value < 100_000_000_000L) value * 1000L else value
    return runCatching {
        SimpleDateFormat("d MMM yyyy", Locale("id", "ID")).format(Date(millis))
    }.getOrDefault("Baru dibuat")
}

fun studioStageLabel(stage: String): String = when (stage.lowercase(Locale.ROOT)) {
    "script" -> "Naskah"
    "voice" -> "Voiceover"
    "asset" -> "Aset"
    "render" -> "Render"
    "publish" -> "Publish"
    else -> stage.ifBlank { "Naskah" }
}

fun studioAssetKindLabel(type: String): String = when (type.lowercase(Locale.ROOT)) {
    "video" -> "VIDEO"
    "image" -> "GAMBAR"
    "audio" -> "AUDIO"
    else -> "FILE"
}

@Composable
fun StudioInfoRow(label: String, value: String, modifier: Modifier = Modifier) {
    val colors = StudioPalette.current
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(text = label, fontSize = 12.sp, color = colors.textSecondary)
        Text(
            text = value,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textPrimary,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
fun StudioSurfaceCard(
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    val colors = StudioPalette.current
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(12.dp))
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        content()
    }
}

@Composable
fun StudioSectionTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        modifier = modifier,
        fontFamily = FontFamily.SansSerif,
        fontSize = 12.sp,
        fontWeight = FontWeight.SemiBold,
        color = StudioPalette.current.textSecondary
    )
}

/** Lembar detail aset: informasi file, bukan tombol mati. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StudioAssetSheet(
    item: GalleryFileItem,
    workspaceName: String = "",
    onDismiss: () -> Unit,
    onDeleted: (() -> Unit)? = null,
) {
    val colors = StudioPalette.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var exporting by remember(item.fullPath) { mutableStateOf(false) }
    var deleting by remember(item.path) { mutableStateOf(false) }
    var showDeleteConfirmation by remember(item.path) { mutableStateOf(false) }
    var exportMessage by remember(item.fullPath) { mutableStateOf<String?>(null) }
    val exportVideo: () -> Unit = {
        if (!exporting) {
            exporting = true
            exportMessage = null
            scope.launch {
                val result = withContext(Dispatchers.IO) {
                    LinuxRuntimeManager.exportVideoToGallery(context, File(item.fullPath))
                }
                exportMessage = result.fold(
                    onSuccess = { "Video tersimpan ke Galeri Android (Movies/ContentStudio)." },
                    onFailure = { "Gagal menyimpan ke Galeri: ${it.message ?: "kesalahan tidak diketahui"}" },
                )
                exporting = false
            }
        }
    }
    val legacyStoragePermission = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        if (granted) exportVideo()
        else exportMessage = "Izin penyimpanan ditolak. Video tidak disalin ke Galeri."
    }
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        containerColor = colors.surface,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = 18.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                text = item.name,
                fontFamily = FontFamily.SansSerif,
                fontSize = 16.sp,
                fontWeight = FontWeight.SemiBold,
                color = colors.textPrimary,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
            StudioInfoRow("Jenis", studioAssetKindLabel(item.type))
            StudioInfoRow("Ukuran", StudioSettings.formatBytes(item.size))
            StudioInfoRow("Diperbarui", formatStudioDate(item.modifiedAt))
            if (workspaceName.isNotBlank()) {
                StudioInfoRow("Workspace", workspaceName)
            }
            if (item.path.isNotBlank()) {
                StudioInfoRow("Lokasi", item.path)
            }
            if (item.fullPath.isNotBlank()) {
                Button(
                    onClick = {
                        try {
                            val source = File(item.fullPath)
                            check(source.isFile) { "File media tidak ditemukan" }
                            val uri = FileProvider.getUriForFile(
                                context,
                                "${context.packageName}.fileprovider",
                                source,
                            )
                            val mime = when (item.type.lowercase(Locale.ROOT)) {
                                "video" -> "video/*"
                                "audio" -> "audio/*"
                                "image" -> "image/*"
                                else -> "*/*"
                            }
                            val viewIntent = Intent(Intent.ACTION_VIEW).apply {
                                setDataAndType(uri, mime)
                                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                            }
                            context.startActivity(Intent.createChooser(viewIntent, "Buka media"))
                        } catch (error: Exception) {
                            exportMessage = "Media tidak dapat dibuka: ${error.message ?: "aplikasi pemutar tidak tersedia"}"
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Putar / Buka Media")
                }
            }
            if (item.path.isNotBlank() && onDeleted != null) {
                Button(
                    onClick = { showDeleteConfirmation = true },
                    enabled = !deleting,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(if (deleting) "Menghapus…" else "Hapus dari Content Studio")
                }
            }
            if (item.type.equals("video", ignoreCase = true) && item.fullPath.isNotBlank()) {
                Button(
                    onClick = {
                        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q &&
                            ContextCompat.checkSelfPermission(context, Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED
                        ) {
                            legacyStoragePermission.launch(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                        } else {
                            exportVideo()
                        }
                    },
                    enabled = !exporting,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    if (exporting) {
                        CircularProgressIndicator()
                    } else {
                        Text("Simpan ke Galeri Android")
                    }
                }
            }
            exportMessage?.let {
                Text(
                    text = it,
                    fontSize = 12.sp,
                    color = colors.textSecondary,
                )
            }
        }
    if (showDeleteConfirmation) {
        AlertDialog(
            onDismissRequest = { if (!deleting) showDeleteConfirmation = false },
            title = { Text("Hapus media?") },
            text = { Text("File ini akan dihapus dari workspace Content Studio dan tidak dapat dipulihkan dari Galeri aplikasi.") },
            confirmButton = {
                TextButton(
                    enabled = !deleting,
                    onClick = {
                        if (!deleting) {
                            deleting = true
                            scope.launch {
                                val removed = withContext(Dispatchers.IO) {
                                    LinuxRuntimeManager.deleteMediaFiles(listOf(item.path))
                                }
                                if (removed) {
                                    StudioRepository.refreshGallery()
                                    showDeleteConfirmation = false
                                    onDeleted?.invoke()
                                } else {
                                    exportMessage = "File gagal dihapus. Galeri mempertahankan data terakhir."
                                }
                                deleting = false
                            }
                        }
                    },
                ) {
                    Text(if (deleting) "Menghapus…" else "Hapus")
                }
            },
            dismissButton = {
                TextButton(
                    enabled = !deleting,
                    onClick = { showDeleteConfirmation = false },
                ) {
                    Text("Batal")
                }
            },
        )
    }
    }
}
