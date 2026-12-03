package com.contentstudio.app.ui.theme

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color

/** Tema aplikasi: mengikuti OS secara default, bisa dipaksa terang/gelap dari Pengaturan. */
enum class StudioThemeMode(val label: String) {
    SYSTEM("Ikuti Sistem"),
    LIGHT("Terang"),
    DARK("Gelap");

    companion object {
        fun from(raw: String?): StudioThemeMode =
            entries.firstOrNull { it.name.equals(raw, ignoreCase = true) } ?: SYSTEM
    }
}

/**
 * Token warna datar (flat) untuk satu mode tema.
 * Tidak ada gradasi, shadow tebal, atau warna neon.
 */
data class StudioColors(
    val isDark: Boolean,
    val bg: Color,
    val surface: Color,
    val pill: Color,
    val border: Color,
    val textPrimary: Color,
    val textSecondary: Color,
    val textMuted: Color,
    val action: Color,
    val onAction: Color,
    val accent: Color,
    val dangerBg: Color,
    val dangerText: Color,
    val dangerBorder: Color,
    val successBg: Color,
    val successText: Color,
    val highlight: Color,
)

/**
 * Sumber tunggal palet aktif. Semua token warna lama (StudioBg, TextPrimary, dst.)
 * adalah getter yang membaca objek ini, jadi satu perubahan mode langsung
 * menyegarkan seluruh layar tanpa mengubah satu pun call-site lama.
 */
object StudioPalette {

    val Light = StudioColors(
        isDark = false,
        bg = Color(0xFFFFFFFF),
        surface = Color(0xFFF6F6F8),
        pill = Color(0xFFECEEF2),
        border = Color(0xFFE4E4E7),
        textPrimary = Color(0xFF111318),
        textSecondary = Color(0xFF646873),
        textMuted = Color(0xFF8B8F99),
        action = Color(0xFF111318),
        onAction = Color(0xFFFFFFFF),
        accent = Color(0xFF3B5A8F),
        dangerBg = Color(0xFFFDECEC),
        dangerText = Color(0xFFB91C1C),
        dangerBorder = Color(0xFFF3C4C4),
        successBg = Color(0xFFE9F9EF),
        successText = Color(0xFF15803D),
        highlight = Color(0xFFECEEF2),
    )

    val Dark = StudioColors(
        isDark = true,
        bg = Color(0xFF121214),
        surface = Color(0xFF1C1C1F),
        pill = Color(0xFF27272A),
        border = Color(0xFF2E2E32),
        textPrimary = Color(0xFFFAFAFA),
        textSecondary = Color(0xFFA1A1AA),
        textMuted = Color(0xFF71717A),
        action = Color(0xFFFAFAFA),
        onAction = Color(0xFF121214),
        accent = Color(0xFF5E81AC),
        dangerBg = Color(0xFF2A1417),
        dangerText = Color(0xFFF87171),
        dangerBorder = Color(0xFF4A1E24),
        successBg = Color(0xFF102619),
        successText = Color(0xFF4ADE80),
        highlight = Color(0xFF27272A),
    )

    /** Palet yang sedang aktif; ditulis oleh ContentStudioTheme sebelum konten digambar. */
    var current: StudioColors by mutableStateOf(Dark)

    val isDark: Boolean get() = current.isDark
}
