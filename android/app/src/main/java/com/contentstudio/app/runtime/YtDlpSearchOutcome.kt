package com.contentstudio.app.runtime

/**
 * A remote YouTube bot challenge may be recorded as an upstream limitation only
 * when yt-dlp exited normally. Signal-style exit codes and native allocator
 * crashes are runtime failures, even when the captured output also mentions a
 * bot challenge.
 */
internal fun isRecoverableYtDlpBotChallenge(exitCode: Int, detail: String): Boolean {
    if (exitCode >= 128) return false

    val normalized = detail.lowercase()
    val nativeFailureMarkers = listOf(
        "scudo error",
        "corrupted chunk header",
        "fatal signal",
        "sigabrt",
        "segmentation fault",
        "core dumped",
    )
    if (nativeFailureMarkers.any { marker -> normalized.contains(marker) }) return false

    return exitCode != 0 &&
        normalized.contains("sign in to confirm") &&
        normalized.contains("not a bot")
}
