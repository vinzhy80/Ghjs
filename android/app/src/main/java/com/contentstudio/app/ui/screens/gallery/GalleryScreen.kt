package com.contentstudio.app.ui.screens.gallery

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.FilterList
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.runtime.GalleryFileItem
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.screens.workspace.StudioAssetSheet
import com.contentstudio.app.ui.screens.workspace.StudioSectionTitle
import com.contentstudio.app.ui.screens.workspace.studioAssetKindLabel
import com.contentstudio.app.ui.theme.StudioPalette

private val GALLERY_FILTERS = listOf("Semua", "Hasil", "Bahan")
private val TYPE_FILTERS = listOf("Semua jenis", "Video", "Gambar", "Audio")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GalleryScreen(modifier: Modifier = Modifier) {
    val colors = StudioPalette.current
    val tree by StudioRepository.galleryTree.collectAsState()
    val refreshState by StudioRepository.galleryRefreshState.collectAsState()
    val scope = rememberCoroutineScope()

    var filter by remember { mutableIntStateOf(0) }
    var typeFilter by remember { mutableStateOf(TYPE_FILTERS.first()) }
    var albumProject by remember { mutableStateOf<String?>(null) }
    var showFilterSheet by remember { mutableStateOf(false) }
    var activeAsset by remember { mutableStateOf<GalleryFileItem?>(null) }
    var galleryRefreshAttempt by remember { mutableIntStateOf(0) }
    var galleryLoading by remember { mutableStateOf(false) }
    var galleryError by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(galleryRefreshAttempt) {
        galleryLoading = true
        galleryError = null
        try {
            StudioRepository.refreshGallery()
        } catch (error: Exception) {
            galleryError = error.message?.takeIf { it.isNotBlank() }
                ?: "Gallery tidak dapat diperbarui. Periksa koneksi Bridge."
        } finally {
            galleryLoading = false
        }
    }

    val finished = remember(tree) { tree.projects.flatMap { it.finished } }
    val raw = remember(tree) { tree.projects.flatMap { it.raw } + tree.general.items }

    val scoped = remember(finished, raw, filter, albumProject) {
        val base = when (filter) {
            1 -> finished
            2 -> raw
            else -> finished + raw
        }
        val project = albumProject
        if (project.isNullOrBlank()) base else base.filter { item ->
            item.path.startsWith("projects/$project/") || item.path.contains("/$project/")
        }
    }

    val latest = remember(scoped, typeFilter) {
        val filtered = when (typeFilter) {
            "Video" -> scoped.filter { it.type == "video" }
            "Gambar" -> scoped.filter { it.type == "image" }
            "Audio" -> scoped.filter { it.type == "audio" }
            else -> scoped
        }
        filtered.sortedByDescending { it.modifiedAt }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(colors.bg)
            .statusBarsPadding()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 18.dp)
                .padding(top = 10.dp, bottom = 8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Galeri",
                modifier = Modifier.weight(1f),
                fontFamily = FontFamily.SansSerif,
                fontSize = 22.sp,
                fontWeight = FontWeight.SemiBold,
                color = colors.textPrimary
            )
            IconButton(onClick = { showFilterSheet = true }) {
                Icon(
                    imageVector = Icons.Outlined.FilterList,
                    contentDescription = "Filter",
                    tint = colors.textPrimary
                )
            }
        }

        if (refreshState.loading && !refreshState.hasLoaded) {
            Text(
                text = "Memuat galeri…",
                modifier = Modifier.padding(horizontal = 18.dp, vertical = 6.dp),
                fontSize = 12.sp,
                color = colors.textSecondary,
            )
        }
        refreshState.error?.let { error ->
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 18.dp, vertical = 6.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(colors.surface)
                    .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                    .padding(12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = if (refreshState.hasLoaded) "Menampilkan data galeri terakhir" else "Galeri gagal dimuat",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = colors.textPrimary,
                    )
                    Text(
                        text = error,
                        fontSize = 11.sp,
                        color = colors.textSecondary,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Text(
                    text = if (refreshState.loading) "Memuat…" else "Coba lagi",
                    modifier = Modifier.clickable(enabled = !refreshState.loading) {
                        scope.launch { StudioRepository.refreshGallery() }
                    },
                    fontSize = 11.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.textPrimary,
                )
            }
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 18.dp)
                .padding(bottom = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            GALLERY_FILTERS.forEachIndexed { index, label ->
                val isActive = filter == index
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (isActive) colors.pill else colors.bg)
                        .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                        .clickable {
                            filter = index
                            albumProject = null
                        }
                        .padding(horizontal = 12.dp, vertical = 6.dp)
                ) {
                    Text(
                        text = label,
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 11.sp,
                        fontWeight = if (isActive) FontWeight.SemiBold else FontWeight.Normal,
                        color = if (isActive) colors.textPrimary else colors.textMuted
                    )
                }
            }
        }

        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .navigationBarsPadding(),
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, bottom = 20.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            if (galleryLoading && tree.projects.isEmpty() && tree.general.items.isEmpty()) {
                item {
                    Text(
                        text = "Memuat galeri...",
                        modifier = Modifier.padding(vertical = 8.dp),
                        fontSize = 12.sp,
                        color = colors.textSecondary
                    )
                }
            }
            galleryError?.let { message ->
                item {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(colors.surface)
                            .border(1.dp, colors.border, RoundedCornerShape(12.dp))
                            .padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text(
                            text = "Galeri belum berhasil diperbarui",
                            fontSize = 12.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = colors.textPrimary
                        )
                        Text(
                            text = message,
                            fontSize = 11.sp,
                            color = colors.textSecondary
                        )
                        Text(
                            text = "Coba lagi",
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .clickable {
                                    galleryRefreshAttempt += 1
                                }
                                .padding(vertical = 6.dp, horizontal = 8.dp),
                            fontSize = 12.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = colors.textPrimary
                        )
                    }
                }
            }
            if (galleryLoading && (tree.projects.isNotEmpty() || tree.general.items.isNotEmpty())) {
                item {
                    Text(
                        text = "Memperbarui galeri...",
                        modifier = Modifier.padding(vertical = 4.dp),
                        fontSize = 11.sp,
                        color = colors.textMuted
                    )
                }
            }
            item {
                StudioSectionTitle("ALBUM", modifier = Modifier.padding(bottom = 4.dp))
            }

            val albums = buildList {
                add(AlbumSpec("Semua Bahan Mentah", raw.size, -2))
                add(AlbumSpec("Semua Hasil Jadi", finished.size, -1))
                tree.projects.forEach { add(AlbumSpec(it.projectName, it.finishedCount + it.rawCount, 0, it.projectName)) }
            }

            items(albums.chunked(2).size) { rowIndex ->
                val rowAlbums = albums.chunked(2)[rowIndex]
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    rowAlbums.forEach { album ->
                        AlbumCard(
                            album = album,
                            selected = when (album.kind) {
                                -2 -> filter == 2 && albumProject == null
                                -1 -> filter == 1 && albumProject == null
                                else -> albumProject == album.projectName
                            },
                            modifier = Modifier.weight(1f),
                            onClick = {
                                when (album.kind) {
                                    -2 -> {
                                        filter = 2
                                        albumProject = null
                                    }

                                    -1 -> {
                                        filter = 1
                                        albumProject = null
                                    }

                                    else -> {
                                        filter = 0
                                        albumProject = album.projectName
                                    }
                                }
                            }
                        )
                    }
                    if (rowAlbums.size == 1) {
                        Box(modifier = Modifier.weight(1f))
                    }
                }
            }

            item {
                StudioSectionTitle("TERBARU", modifier = Modifier.padding(top = 8.dp, bottom = 4.dp))
            }

            if (latest.isEmpty() && galleryError == null && !galleryLoading) {
                item {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(colors.surface)
                            .border(1.dp, colors.border, RoundedCornerShape(12.dp))
                            .padding(18.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = when {
                                !refreshState.hasLoaded && refreshState.loading -> "Memuat galeri…"
                                !refreshState.hasLoaded && refreshState.error != null -> "Galeri belum tersedia"
                                else -> "Belum ada aset"
                            },
                            fontFamily = FontFamily.SansSerif,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.Medium,
                            color = colors.textPrimary
                        )
                        Text(
                            text = when {
                                !refreshState.hasLoaded && refreshState.error != null -> "Bridge belum dapat dihubungi. Gunakan Coba lagi untuk memuat ulang."
                                else -> "Aset hasil render dan bahan mentah akan muncul di sini."
                            },
                            fontFamily = FontFamily.SansSerif,
                            fontSize = 12.sp,
                            color = colors.textSecondary
                        )
                    }
                }
            }

            items(latest.chunked(3).size) { rowIndex ->
                val rowItems = latest.chunked(3)[rowIndex]
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    rowItems.forEach { item ->
                        GalleryTile(
                            item = item,
                            modifier = Modifier.weight(1f),
                            onClick = { activeAsset = item }
                        )
                    }
                    repeat(3 - rowItems.size) {
                        Box(modifier = Modifier.weight(1f))
                    }
                }
            }
        }
    }

    if (showFilterSheet) {
        ModalBottomSheet(
            onDismissRequest = { showFilterSheet = false },
            containerColor = colors.surface,
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding()
                    .padding(horizontal = 18.dp)
                    .padding(bottom = 22.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    text = "Filter jenis aset",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.textSecondary
                )
                TYPE_FILTERS.forEach { type ->
                    val isSelected = type == typeFilter
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(if (isSelected) colors.pill else colors.surface)
                            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                            .clickable {
                                typeFilter = type
                                showFilterSheet = false
                            }
                            .padding(horizontal = 12.dp, vertical = 11.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = type,
                            modifier = Modifier.weight(1f),
                            fontFamily = FontFamily.SansSerif,
                            fontSize = 13.sp,
                            color = colors.textPrimary
                        )
                        if (isSelected) {
                            Text(text = "AKTIF", fontSize = 10.sp, color = colors.textSecondary)
                        }
                    }
                }
            }
        }
    }

    activeAsset?.let { asset ->
        StudioAssetSheet(
            item = asset,
            workspaceName = albumProject.orEmpty(),
            onDismiss = { activeAsset = null }
        )
    }
}

private data class AlbumSpec(
    val title: String,
    val count: Int,
    val kind: Int,
    val projectName: String = "",
)

@Composable
private fun AlbumCard(
    album: AlbumSpec,
    selected: Boolean,
    modifier: Modifier,
    onClick: () -> Unit,
) {
    val colors = StudioPalette.current
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(if (selected) colors.pill else colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(12.dp))
            .clickable { onClick() }
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(1.6f)
                .clip(RoundedCornerShape(8.dp))
                .background(colors.pill),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = album.count.toString(),
                fontFamily = FontFamily.SansSerif,
                fontSize = 16.sp,
                fontWeight = FontWeight.SemiBold,
                color = colors.textSecondary
            )
        }
        Text(
            text = album.title,
            fontFamily = FontFamily.SansSerif,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textPrimary,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
private fun GalleryTile(
    item: GalleryFileItem,
    modifier: Modifier,
    onClick: () -> Unit,
) {
    val colors = StudioPalette.current
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .background(colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
            .clickable { onClick() }
            .padding(8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(1f)
                .clip(RoundedCornerShape(8.dp))
                .background(colors.pill),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = studioAssetKindLabel(item.type),
                fontSize = 9.sp,
                fontWeight = FontWeight.Bold,
                color = colors.textMuted
            )
        }
        Text(
            text = item.name,
            fontFamily = FontFamily.SansSerif,
            fontSize = 10.sp,
            color = colors.textPrimary,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
    }
}
