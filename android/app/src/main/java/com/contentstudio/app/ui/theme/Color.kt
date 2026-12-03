package com.contentstudio.app.ui.theme

// Token lama tetap dipertahankan sebagai getter adaptif agar semua layar lama
// otomatis mengikuti tema OS. Sumber warna ada di StudioPalette.

val BgDark get() = StudioBg
val SurfaceCard get() = StudioSurface
val BorderSubtle get() = StudioBorder

val ActionSolidBg get() = StudioPrimary
val ActionSolidText get() = StudioPrimaryText
val CardHighlight get() = StudioSurfaceElevated

val UserBubbleBg get() = StudioSurfaceElevated
val UserBubbleBorder get() = StudioBorder

val BadgeGreenBg get() = StudioBadgeGreenBg
val BadgeGreenText get() = StudioBadgeGreenText

val ErrorCardBg get() = StudioDangerBg
val ErrorCardBorder get() = StudioPalette.current.dangerBorder
val ErrorCardText get() = StudioDangerText

val ProgressBarTrack get() = StudioSurfaceElevated
val ProgressBarFill get() = StudioAccent
val ProgressBarError get() = StudioDangerText

val InputContainerBg get() = StudioSurfaceElevated
val InputContainerBorder get() = StudioBorder
