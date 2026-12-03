package com.contentstudio.app.runtime

import android.content.Context
import android.os.Build
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Menyimpan stacktrace crash terakhir secara lokal agar bisa disalin pengguna. */
object CrashStore {

    private const val FILE_NAME = "crash_last.txt"

    fun file(context: Context): File =
        File(context.applicationContext.filesDir, FILE_NAME)

    fun record(context: Context, thread: Thread?, throwable: Throwable) {
        runCatching {
            val stamp = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.getDefault()).format(Date())
            val header = buildString {
                appendLine("ContentStudio crash")
                appendLine("Waktu   : $stamp")
                appendLine("Thread  : ${thread?.name ?: "-"}")
                appendLine("Aplikasi: ${context.packageName}")
                appendLine(
                    "Perangkat: ${Build.MANUFACTURER} ${Build.MODEL} · Android " +
                        "${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})"
                )
                appendLine("----------------------------------------")
            }
            file(context).writeText(header + throwable.stackTraceToString())
        }
    }

    fun read(context: Context): String? =
        runCatching { file(context).takeIf { it.exists() }?.readText() }.getOrNull()

    fun clear(context: Context) {
        runCatching { file(context).delete() }
    }
}
