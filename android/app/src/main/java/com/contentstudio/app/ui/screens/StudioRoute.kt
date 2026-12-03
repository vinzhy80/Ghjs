package com.contentstudio.app.ui.screens

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CollectionsBookmark
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.VideoLibrary
import androidx.compose.ui.graphics.vector.ImageVector

enum class StudioTab(val title: String, val icon: ImageVector) {
    HOME("Beranda", Icons.Outlined.Home),
    WORKSPACE("Workspace", Icons.Outlined.VideoLibrary),
    GALLERY("Galeri", Icons.Outlined.CollectionsBookmark),
}

sealed interface StudioRoute {
    object Home : StudioRoute
    object WorkspaceList : StudioRoute
    data class Workspace(val name: String) : StudioRoute
    object Gallery : StudioRoute
    object Settings : StudioRoute
    object Chat : StudioRoute
    data class Board(val name: String) : StudioRoute
    data class Voice(val name: String?) : StudioRoute
    object AiKeys : StudioRoute
    object RuntimeSettings : StudioRoute
    object Extensions : StudioRoute
}
