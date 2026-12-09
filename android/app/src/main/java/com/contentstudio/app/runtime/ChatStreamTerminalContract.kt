package com.contentstudio.app.runtime

/**
 * An SSE connection is complete only after the server sends an explicit
 * terminal "done" or "error" event. Transport EOF by itself is ambiguous and
 * must never be promoted to a successful AI response.
 */
internal object ChatStreamTerminalContract {
    const val incompleteEofError: String =
        "Aliran chat terputus sebelum server mengirim status selesai. Periksa koneksi lalu coba lagi."

    fun errorAtEof(terminalEventReceived: Boolean): String? =
        if (terminalEventReceived) null else incompleteEofError
}
