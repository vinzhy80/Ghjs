package com.contentstudio.app.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.dp

/**
 * Token desain ContentStudio. Semua warna adalah getter adaptif yang membaca
 * [StudioPalette], sehingga mode terang/gelap OS langsung berlaku.
 */
object StudioDesignSystem {

    private val colors get() = StudioPalette.current

    // ── Permukaan datar (flat matte) ──
    val BgCanvas get() = colors.bg
    val BgSurface get() = colors.surface
    val BgElevated get() = colors.pill
    val DividerSubtle get() = colors.border
    val ThinkingLine get() = colors.border

    // ── Warna tipografi ──
    val TextPrimary get() = colors.textPrimary
    val TextSecondary get() = colors.textSecondary
    val TextMuted get() = colors.textMuted

    // ── Aksen semantik ──
    val AccentSuccess get() = colors.successText
    val AccentDanger get() = colors.dangerText
    val AccentBlue get() = colors.accent

    // ── Bentuk standar (10dp–12dp, flat) ──
    val ShapeCard = RoundedCornerShape(12.dp)
    val ShapeButton = RoundedCornerShape(10.dp)
    val ShapeChip = RoundedCornerShape(10.dp)
    val ShapeInput = RoundedCornerShape(12.dp)
}
