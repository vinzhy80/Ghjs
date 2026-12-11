package com.contentstudio.app.runtime

import android.content.Context
import android.net.Uri
import android.system.Os
import android.system.OsConstants
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileOutputStream
import java.nio.ByteBuffer
import java.nio.charset.CodingErrorAction

/**
 * Imports an explicitly user-selected Netscape cookies.txt file into app-private
 * storage. Cookie values are never logged, placed in preferences, or sent to Bridge.
 */
internal object YtDlpCookieStore {
    private const val MAX_COOKIE_BYTES = 2 * 1024 * 1024
    private const val COOKIE_FILE_NAME = "yt-dlp-cookies.txt"
    private const val OWNER_READ_WRITE = 0b110000000

    internal fun validateNetscapeCookieFileText(content: String): Int {
        require(content.isNotBlank() && !content.contains('\u0000')) {
            "File cookies kosong atau bukan teks Netscape."
        }
        require(content.toByteArray(Charsets.UTF_8).size <= MAX_COOKIE_BYTES) {
            "Ukuran file cookies melebihi 2 MiB."
        }
        val lines = content.lineSequence().toList()
        val hasHeader = lines.take(8).any {
            it.trim() == "# Netscape HTTP Cookie File" || it.trim() == "# HTTP Cookie File"
        }
        require(hasHeader) { "Gunakan format Netscape HTTP Cookie File." }

        var count = 0
        var hasYoutubeCookie = false
        for (line in lines) {
            if (line.isBlank() || (line.startsWith("#") && !line.startsWith("#HttpOnly_"))) continue
            val fields = line.split('\t', limit = 7)
            require(fields.size == 7) { "Baris cookies tidak valid." }
            val domain = fields[0].removePrefix("#HttpOnly_").removePrefix(".").lowercase()
            val includeSubdomains = fields[1].uppercase()
            val cookiePath = fields[2]
            val secure = fields[3].uppercase()
            val expiry = fields[4]
            val name = fields[5]
            require(
                domain.matches(Regex("[a-z0-9.-]+")) &&
                    includeSubdomains in setOf("TRUE", "FALSE") &&
                    cookiePath.startsWith("/") &&
                    secure in setOf("TRUE", "FALSE") &&
                    expiry.isNotEmpty() && expiry.all { it.isDigit() } &&
                    name.isNotBlank()
            ) { "Atribut cookies tidak valid." }
            count += 1
            if (domain == "youtube.com" || domain.endsWith(".youtube.com")) {
                hasYoutubeCookie = true
            }
        }
        require(count > 0 && hasYoutubeCookie) {
            "File cookies tidak berisi cookie untuk domain YouTube."
        }
        return count
    }

    private fun privateCookieDirectory(homeDirectory: File): File {
        val home = homeDirectory.canonicalFile
        require(home.isDirectory) { "Home runtime aplikasi tidak tersedia." }
        val config = File(home, ".config")
        if (!config.exists()) require(config.mkdir() || config.isDirectory) {
            "Tidak dapat membuat direktori konfigurasi privat."
        }
        require(config.isDirectory && config.canonicalFile == config.absoluteFile) {
            "Direktori konfigurasi cookies tidak aman."
        }
        val studio = File(config, "contentstudio")
        if (!studio.exists()) require(studio.mkdir() || studio.isDirectory) {
            "Tidak dapat membuat direktori cookies privat."
        }
        require(studio.isDirectory && studio.canonicalFile == studio.absoluteFile) {
            "Direktori cookies tidak aman."
        }
        require(studio.canonicalFile.parentFile == config.canonicalFile) {
            "Direktori cookies keluar dari storage privat aplikasi."
        }
        return studio
    }

    fun cookieFile(context: Context): File {
        val home = File(BootstrapInstaller.getPaths(context).homeDir)
        return File(privateCookieDirectory(home), COOKIE_FILE_NAME)
    }

    fun hasCookies(context: Context): Boolean {
        return try {
            val file = cookieFile(context)
            if (!file.isFile || file.canonicalFile != file.absoluteFile) return false
            val metadata = Os.lstat(file.absolutePath)
            if ((metadata.st_mode and OsConstants.S_IFMT) != OsConstants.S_IFREG) return false
            if ((metadata.st_mode and 0b111111111) != OWNER_READ_WRITE) return false
            if (metadata.st_size <= 0L || metadata.st_size > MAX_COOKIE_BYTES) return false
            validateNetscapeCookieFileText(file.readText(Charsets.UTF_8)) > 0
        } catch (_: Exception) {
            false
        }
    }

    fun importFromUri(context: Context, uri: Uri): Int {
        val bytes = ByteArrayOutputStream()
        context.contentResolver.openInputStream(uri)?.use { input ->
            val buffer = ByteArray(8192)
            var total = 0
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                total += read
                require(total <= MAX_COOKIE_BYTES) { "File cookies melebihi batas 2 MiB." }
                bytes.write(buffer, 0, read)
            }
        } ?: throw IllegalArgumentException("File cookies tidak dapat dibuka.")

        val raw = bytes.toByteArray()
        val decoder = Charsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
        val content = decoder.decode(ByteBuffer.wrap(raw)).toString()
        val count = validateNetscapeCookieFileText(content)

        val target = cookieFile(context)
        if (target.exists()) {
            require(target.isFile && target.canonicalFile == target.absoluteFile) {
                "File cookies lama bukan file reguler privat."
            }
        }
        val temp = File.createTempFile(".yt-dlp-cookies-", ".tmp", target.parentFile)
        try {
            FileOutputStream(temp).use { output ->
                output.write(raw)
                output.fd.sync()
            }
            Os.chmod(temp.absolutePath, OWNER_READ_WRITE)
            // POSIX rename in the same directory atomically replaces an older cookie file.
            Os.rename(temp.absolutePath, target.absolutePath)
            Os.chmod(target.absolutePath, OWNER_READ_WRITE)
        } finally {
            if (temp.exists()) temp.delete()
        }
        return count
    }

    fun remove(context: Context): Boolean {
        return try {
            val target = cookieFile(context)
            if (!target.exists()) true
            else if (!target.isFile || target.canonicalFile != target.absoluteFile) false
            else target.delete()
        } catch (_: Exception) {
            false
        }
    }
}
