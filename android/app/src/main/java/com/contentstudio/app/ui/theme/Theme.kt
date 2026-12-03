package com.contentstudio.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.unit.dp
import com.contentstudio.app.data.StudioSettings

val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(10.dp),
    large = RoundedCornerShape(12.dp),
    extraLarge = RoundedCornerShape(12.dp)
)

/**
 * Tema otomatis: mengikuti OS (isSystemInDarkTheme) kecuali pengguna memilih
 * Terang/Gelap di Pengaturan. Palet ditulis ke [StudioPalette] agar semua token
 * warna lama ikut berubah tanpa mengubah call-site.
 */
@Composable
fun ContentStudioTheme(content: @Composable () -> Unit) {
    val mode by StudioSettings.themeMode.collectAsState()
    val systemDark = isSystemInDarkTheme()
    val isDark = when (mode) {
        StudioThemeMode.SYSTEM -> systemDark
        StudioThemeMode.LIGHT -> false
        StudioThemeMode.DARK -> true
    }

    val colors = if (isDark) StudioPalette.Dark else StudioPalette.Light
    SideEffect { StudioPalette.current = colors }

    val scheme = if (isDark) {
        darkColorScheme(
            primary = colors.action,
            onPrimary = colors.onAction,
            primaryContainer = colors.pill,
            onPrimaryContainer = colors.textPrimary,
            secondary = colors.pill,
            onSecondary = colors.textPrimary,
            background = colors.bg,
            onBackground = colors.textPrimary,
            surface = colors.surface,
            onSurface = colors.textPrimary,
            surfaceVariant = colors.pill,
            onSurfaceVariant = colors.textSecondary,
            outline = colors.border,
            error = colors.dangerText,
            onError = colors.bg
        )
    } else {
        lightColorScheme(
            primary = colors.action,
            onPrimary = colors.onAction,
            primaryContainer = colors.pill,
            onPrimaryContainer = colors.textPrimary,
            secondary = colors.pill,
            onSecondary = colors.textPrimary,
            background = colors.bg,
            onBackground = colors.textPrimary,
            surface = colors.surface,
            onSurface = colors.textPrimary,
            surfaceVariant = colors.pill,
            onSurfaceVariant = colors.textSecondary,
            outline = colors.border,
            error = colors.dangerText,
            onError = colors.bg
        )
    }

    MaterialTheme(
        colorScheme = scheme,
        typography = Typography,
        shapes = AppShapes,
        content = content
    )
}
