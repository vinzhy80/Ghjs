package com.contentstudio.app.ui.screens.workspace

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
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.contentstudio.app.runtime.StudioRepository
import com.contentstudio.app.ui.theme.StudioPalette
import kotlinx.coroutines.launch

@Composable
fun WorkspaceDetailsScreen(
    workspaceName: String,
    modifier: Modifier = Modifier,
    onBack: () -> Unit,
    onOpenBoard: () -> Unit,
    onOpenVoice: () -> Unit,
    onOpenChat: () -> Unit,
) {
    val colors = StudioPalette.current
    val workspaces by StudioRepository.workspaces.collectAsState()
    val galleryTree by StudioRepository.galleryTree.collectAsState()
    val workspaceRefreshState by StudioRepository.workspaceRefreshState.collectAsState()
    val galleryRefreshState by StudioRepository.galleryRefreshState.collectAsState()
    val scope = rememberCoroutineScope()

    var tabIndex by remember(workspaceName) { mutableIntStateOf(0) }
    var searchOpen by remember { mutableStateOf(false) }
    var query by remember { mutableStateOf("") }
    var showCreateProject by remember { mutableStateOf(false) }

    val workspace = workspaces.firstOrNull { it.name == workspaceName }
    val folder = galleryTree.projects.firstOrNull { it.projectName == workspaceName }
    val items = remember(folder) {
        if (folder == null) emptyList() else folder.finished + folder.raw
    }
    val visibleItems = remember(items, query) {
        if (query.isBlank()) items
        else items.filter { it.name.contains(query, ignoreCase = true) }
    }

    LaunchedEffect(workspaceName) {
        runCatching { StudioRepository.refreshWorkspaces() }
        runCatching { StudioRepository.refreshGallery() }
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
                .padding(horizontal = 8.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            IconButton(onClick = onBack) {
                Icon(
                    imageVector = Icons.Outlined.ArrowBack,
                    contentDescription = "Kembali",
                    tint = colors.textPrimary
                )
            }
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = workspaceName,
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 17.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.textPrimary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Text(
                    text = "${items.size} aset · ${workspace?.aspectRatio ?: "9:16"}",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 11.sp,
                    color = colors.textSecondary
                )
            }
            IconButton(onClick = {
                searchOpen = !searchOpen
                if (!searchOpen) query = ""
            }) {
                Icon(
                    imageVector = Icons.Outlined.Search,
                    contentDescription = "Cari",
                    tint = if (searchOpen) colors.textSecondary else colors.textPrimary
                )
            }
        }

        val refreshErrors = listOfNotNull(
            workspaceRefreshState.error,
            galleryRefreshState.error,
        ).distinct()
        if (refreshErrors.isNotEmpty()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 18.dp, vertical = 6.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(colors.pill)
                    .clickable {
                        scope.launch {
                            StudioRepository.refreshWorkspaces()
                            StudioRepository.refreshGallery()
                        }
                    }
                    .padding(horizontal = 12.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        text = "Sebagian data workspace belum diperbarui",
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                        color = colors.dangerText,
                    )
                    Text(
                        text = refreshErrors.joinToString(" · "),
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 11.sp,
                        color = colors.textSecondary,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Text(
                    text = "COBA LAGI",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.textPrimary,
                )
            }
        }

        if (searchOpen) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 18.dp)
                    .padding(bottom = 10.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(colors.pill)
                    .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                    .padding(horizontal = 12.dp, vertical = 10.dp)
            ) {
                BasicTextField(
                    value = query,
                    onValueChange = { query = it },
                    singleLine = true,
                    textStyle = TextStyle(
                        color = colors.textPrimary,
                        fontSize = 13.sp,
                        fontFamily = FontFamily.SansSerif
                    ),
                    cursorBrush = SolidColor(colors.textPrimary),
                    modifier = Modifier.fillMaxWidth(),
                    decorationBox = { inner ->
                        Box {
                            if (query.isEmpty()) {
                                Text(
                                    text = "Cari proyek atau aset",
                                    fontSize = 13.sp,
                                    color = colors.textMuted
                                )
                            }
                            inner()
                        }
                    }
                )
            }
        }

        WorkspaceTabs(
            selected = tabIndex,
            onSelect = { tabIndex = it },
            modifier = Modifier.padding(horizontal = 18.dp),
        )

        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .navigationBarsPadding()
        ) {
            when (tabIndex) {
                0 -> WorkspaceProjectsTab(
                    workspaceName = workspaceName,
                    stage = workspace?.stage.orEmpty(),
                    aspectRatio = workspace?.aspectRatio ?: "9:16",
                    filesCount = workspace?.filesCount ?: items.size,
                    updatedAt = workspace?.updatedAt ?: 0L,
                    assets = visibleItems.take(5),
                    onOpenBoard = onOpenBoard,
                    onOpenVoice = onOpenVoice,
                    onOpenChat = onOpenChat,
                    onNewProject = { showCreateProject = true },
                )

                1 -> WorkspaceAssetsTab(items = visibleItems)

                else -> WorkspaceGuideTab(workspaceName = workspaceName)
            }
        }
    }

    if (showCreateProject) {
        StudioCreateWorkspaceDialog(
            title = "Proyek Baru",
            onDismiss = { showCreateProject = false },
            onCreated = {
                showCreateProject = false
                runCatching { StudioRepository.refreshAll() }
            }
        )
    }
}

@Composable
private fun WorkspaceTabs(
    selected: Int,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = StudioPalette.current
    val labels = listOf("Proyek", "Galeri", "Panduan")
    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(top = 4.dp, bottom = 12.dp)
            .clip(RoundedCornerShape(10.dp))
            .background(colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(3.dp)
    ) {
        labels.forEachIndexed { index, label ->
            val isSelected = selected == index
            Box(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(8.dp))
                    .background(if (isSelected) colors.pill else colors.surface)
                    .clickable { onSelect(index) }
                    .padding(vertical = 8.dp),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = label,
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 12.sp,
                    fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                    color = if (isSelected) colors.textPrimary else colors.textMuted
                )
            }
        }
    }
}

@Composable
private fun WorkspaceProjectsTab(
    workspaceName: String,
    stage: String,
    aspectRatio: String,
    filesCount: Int,
    updatedAt: Long,
    assets: List<com.contentstudio.app.runtime.GalleryFileItem>,
    onOpenBoard: () -> Unit,
    onOpenVoice: () -> Unit,
    onOpenChat: () -> Unit,
    onNewProject: () -> Unit,
) {
    val colors = StudioPalette.current
    var activeAsset by remember { mutableStateOf<com.contentstudio.app.runtime.GalleryFileItem?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp)
            .padding(bottom = 20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        StudioSurfaceCard {
            StudioSectionTitle("RINGKASAN")
            StudioInfoRow("Tahap", studioStageLabel(stage))
            StudioInfoRow("Rasio", aspectRatio)
            StudioInfoRow("Jumlah proyek", filesCount.toString())
            StudioInfoRow("Diperbarui", formatStudioDate(updatedAt))
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
            ActionTile("Board Produksi", Modifier.weight(1f), onOpenBoard)
            ActionTile("Voiceover", Modifier.weight(1f), onOpenVoice)
            ActionTile("Chat Agen", Modifier.weight(1f), onOpenChat)
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(10.dp))
                .background(colors.pill)
                .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                .clickable { onNewProject() }
                .padding(vertical = 11.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "+ Proyek Baru",
                fontFamily = FontFamily.SansSerif,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
                color = colors.textPrimary
            )
        }

        StudioSectionTitle("ASET TERBARU", modifier = Modifier.padding(top = 4.dp))

        if (assets.isEmpty()) {
            StudioSurfaceCard {
                Text(
                    text = "Belum ada aset di workspace ini.",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 12.sp,
                    color = colors.textSecondary
                )
            }
        } else {
            assets.forEach { asset ->
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(colors.surface)
                        .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                        .clickable { activeAsset = asset }
                        .padding(horizontal = 12.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = studioAssetKindLabel(asset.type),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                        color = colors.textSecondary
                    )
                    Text(
                        text = asset.name,
                        modifier = Modifier.weight(1f),
                        fontFamily = FontFamily.SansSerif,
                        fontSize = 12.sp,
                        color = colors.textPrimary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }

        Text(
            text = "Panduan workspace menyimpan aturan kreatif yang nanti dipakai engine pada Tahap 2.",
            fontFamily = FontFamily.SansSerif,
            fontSize = 11.sp,
            color = colors.textMuted
        )
    }

    activeAsset?.let { asset ->
        StudioAssetSheet(
            item = asset,
            workspaceName = workspaceName,
            onDismiss = { activeAsset = null }
        )
    }
}

@Composable
private fun WorkspaceAssetsTab(items: List<com.contentstudio.app.runtime.GalleryFileItem>) {
    val colors = StudioPalette.current
    var activeAsset by remember { mutableStateOf<com.contentstudio.app.runtime.GalleryFileItem?>(null) }

    if (items.isEmpty()) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(18.dp)
        ) {
            StudioSurfaceCard {
                Text(
                    text = "Galeri workspace masih kosong.",
                    fontFamily = FontFamily.SansSerif,
                    fontSize = 12.sp,
                    color = colors.textSecondary
                )
            }
        }
        return
    }

    LazyVerticalGrid(
        columns = GridCells.Fixed(3),
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, bottom = 20.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(items, key = { it.id }) { item ->
            Column(
                modifier = Modifier
                    .clip(RoundedCornerShape(10.dp))
                    .background(colors.pill)
                    .border(1.dp, colors.border, RoundedCornerShape(10.dp))
                    .clickable { activeAsset = item }
                    .padding(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .aspectRatio(1f)
                        .clip(RoundedCornerShape(8.dp))
                        .background(colors.surface),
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
    }

    activeAsset?.let { asset ->
        StudioAssetSheet(item = asset, onDismiss = { activeAsset = null })
    }
}

@Composable
private fun ActionTile(label: String, modifier: Modifier, onClick: () -> Unit) {
    val colors = StudioPalette.current
    Box(
        modifier = modifier
            .height(42.dp)
            .clip(RoundedCornerShape(10.dp))
            .background(colors.surface)
            .border(1.dp, colors.border, RoundedCornerShape(10.dp))
            .clickable { onClick() }
            .padding(horizontal = 6.dp),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = label,
            fontFamily = FontFamily.SansSerif,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
            color = colors.textPrimary,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}
