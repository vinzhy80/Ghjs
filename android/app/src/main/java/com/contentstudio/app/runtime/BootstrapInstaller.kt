package com.contentstudio.app.runtime

import android.content.Context
import android.os.Build
import android.system.Os
import android.util.Log
import java.io.BufferedReader
import java.io.File
import java.io.FileOutputStream
import java.io.InputStreamReader
import java.nio.charset.StandardCharsets
import java.util.zip.ZipInputStream

/**
 * Mengekstrak arsip Termux bootstrap dari assets APK ke direktori data privat aplikasi,
 * membangun symlink dari SYMLINKS.txt, dan menyesuaikan konfigurasi apt/dpkg.
 * Diadaptasi dari implementasi MIT AnyClaw BootstrapInstaller.kt.
 */
object BootstrapInstaller {

    private const val TAG = "BootstrapInstaller"
    private const val MAX_ARCHIVE_ENTRIES = 100_000
    private const val MAX_ENTRY_BYTES = 512L * 1024L * 1024L
    private const val MAX_TOTAL_EXPANDED_BYTES = 1024L * 1024L * 1024L
    private const val MAX_SYMLINKS_FILE_BYTES = 4L * 1024L * 1024L

    data class Paths(
        val filesDir: String,
        val prefixDir: String,
        val homeDir: String,
        val tmpDir: String,
    )

    fun getPaths(context: Context): Paths {
        val filesDir = context.filesDir.absolutePath
        return Paths(
            filesDir = filesDir,
            prefixDir = "$filesDir/usr",
            homeDir = "$filesDir/home",
            tmpDir = "$filesDir/usr/tmp",
        )
    }

    fun isBootstrapInstalled(context: Context): Boolean {
        val paths = getPaths(context)
        val prefix = File(paths.prefixDir)
        return !isSymlink(prefix) && prefix.isDirectory && File(prefix, "bin/sh").isFile
    }

    fun install(
        context: Context,
        onProgress: (String) -> Unit = {},
    ) {
        val paths = getPaths(context)
        val prefixFile = File(paths.prefixDir)
        if (isSymlink(prefixFile)) {
            throw RuntimeException("Direktori prefix bootstrap tidak boleh berupa symlink")
        }

        if (prefixFile.isDirectory && File(prefixFile, "bin/sh").isFile) {
            Log.i(TAG, "Bootstrap sudah terpasang di ${paths.prefixDir}")
            File(paths.homeDir).mkdirs()
            File(paths.tmpDir).mkdirs()
            return
        }

        onProgress("Mengekstrak arsip Linux bootstrap...")

        val stagingPath = "${paths.filesDir}/usr-staging"
        val stagingFile = File(stagingPath)

        if (stagingFile.exists() || isSymlink(stagingFile)) {
            deleteRecursive(stagingFile)
        }

        val archName = determineArchName()
        val assetName = "bootstrap-$archName.zip"
        val termuxPrefix = "/data/data/com.termux/files/usr"

        Log.i(TAG, "Mengekstrak $assetName ke $stagingPath")

        val buffer = ByteArray(8192)
        val symlinks = mutableListOf<Pair<String, String>>()
        val stagingCanonical = stagingFile.canonicalFile
        var entryCount = 0
        var totalExpandedBytes = 0L

        context.assets.open(assetName).use { assetStream ->
            ZipInputStream(assetStream).use { zip ->
                var entry = zip.nextEntry
                while (entry != null) {
                    entryCount += 1
                    if (entryCount > MAX_ARCHIVE_ENTRIES) throw RuntimeException("Arsip bootstrap melebihi batas jumlah entri")
                    val name = entry.name
                    if (name.isBlank() || name.indexOf(0.toChar()) >= 0 || name.startsWith("/") || name.startsWith("\\") ||
                        Regex("^[A-Za-z]:").containsMatchIn(name) || name.split('/').any { it == ".." }) {
                        throw RuntimeException("Path entri ZIP tidak aman: $name")
                    }
                    if (name == "SYMLINKS.txt") {
                        val bytes = readEntryBounded(zip, MAX_SYMLINKS_FILE_BYTES)
                        totalExpandedBytes += bytes.size
                        val text = String(bytes, StandardCharsets.UTF_8)
                        text.lineSequence().forEachIndexed { lineIndex, rawLine ->
                            val line = rawLine.trim()
                            if (line.isNotEmpty()) {
                                val parts = line.split("←")
                                if (parts.size != 2 || parts.any { it.isBlank() }) throw RuntimeException("Format SYMLINKS.txt tidak valid pada baris ${lineIndex + 1}")
                                val rawTarget = parts[0].trim()
                                val rawLink = parts[1].trim()
                                if (rawTarget.indexOf(0.toChar()) >= 0 || rawLink.indexOf(0.toChar()) >= 0 || rawLink.startsWith("/") || rawLink.startsWith("\\") ||
                                    Regex("^[A-Za-z]:").containsMatchIn(rawLink) || rawLink.split('/').any { it == ".." }) {
                                    throw RuntimeException("Definisi symlink tidak aman pada baris ${lineIndex + 1}")
                                }
                                val linkFile = File(stagingCanonical, rawLink).canonicalFile
                                if (!isWithin(stagingCanonical, linkFile)) throw RuntimeException("Lokasi symlink keluar dari staging: $rawLink")
                                val mappedTarget = if (rawTarget.startsWith(termuxPrefix)) paths.prefixDir + rawTarget.removePrefix(termuxPrefix) else rawTarget
                                val finalLink = File(paths.prefixDir, rawLink).canonicalFile
                                val resolvedTarget = if (File(mappedTarget).isAbsolute) File(mappedTarget).canonicalFile else File(finalLink.parentFile, mappedTarget).canonicalFile
                                if (!isWithin(File(paths.prefixDir), resolvedTarget)) throw RuntimeException("Target symlink keluar dari prefix: $rawTarget")
                                ensureParentDir(linkFile.parentFile ?: stagingCanonical)
                                symlinks.add(mappedTarget to linkFile.absolutePath)
                            }
                        }
                    } else {
                        val targetFile = File(stagingCanonical, name).canonicalFile
                        if (!isWithin(stagingCanonical, targetFile)) throw RuntimeException("Path entri ZIP keluar dari staging: $name")
                        if (entry.isDirectory) {
                            if (!targetFile.isDirectory && !targetFile.mkdirs()) throw RuntimeException("Gagal membuat direktori bootstrap: $name")
                        } else {
                            ensureParentDir(targetFile.parentFile ?: stagingCanonical)
                            var entryBytes = 0L
                            FileOutputStream(targetFile).use { out ->
                                while (true) {
                                    val count = zip.read(buffer)
                                    if (count == -1) break
                                    entryBytes += count
                                    totalExpandedBytes += count
                                    if (entryBytes > MAX_ENTRY_BYTES || totalExpandedBytes > MAX_TOTAL_EXPANDED_BYTES) throw RuntimeException("Ukuran hasil ekstraksi bootstrap melewati batas aman")
                                    out.write(buffer, 0, count)
                                }
                            }
                            if (shouldBeExecutable(name)) Os.chmod(targetFile.absolutePath, 0b111_000_000)
                        }
                    }
                    if (totalExpandedBytes > MAX_TOTAL_EXPANDED_BYTES) throw RuntimeException("Ukuran hasil ekstraksi bootstrap melewati batas aman")
                    zip.closeEntry()
                    entry = zip.nextEntry
                }
            }
        }

        if (symlinks.isEmpty()) {
            throw RuntimeException("SYMLINKS.txt tidak ditemukan di dalam arsip bootstrap")
        }

        onProgress("Membangun symlink sistem...")
        for ((target, linkPath) in symlinks) {
            try {
                val linkFile = File(linkPath)
                if (linkFile.exists() || linkFile.isDirectory) deleteRecursive(linkFile)
                Os.symlink(target, linkPath)
            } catch (e: Exception) {
                throw RuntimeException("Gagal membuat symlink bootstrap wajib: $linkPath -> $target", e)
            }
        }

        if (prefixFile.exists() || isSymlink(prefixFile)) {
            deleteRecursive(prefixFile)
        }
        if (!stagingFile.renameTo(prefixFile)) {
            throw RuntimeException("Gagal memindahkan $stagingPath ke ${paths.prefixDir}")
        }

        File(paths.homeDir).mkdirs()
        File(paths.tmpDir).mkdirs()

        onProgress("Mengonfigurasi apt dan dpkg...")
        fixTermuxPaths(paths)

        Log.i(TAG, "Bootstrap berhasil dipasang di ${paths.prefixDir}")
    }

    private fun fixTermuxPaths(paths: Paths) {
        val prefix = paths.prefixDir
        val termuxPrefix = "/data/data/com.termux/files/usr"

        val aptConf = File(prefix, "etc/apt/apt.conf")
        ensureParentDir(aptConf.parentFile!!)
        aptConf.writeText(
            """
            Dir "/";
            Dir::State "$prefix/var/lib/apt/";
            Dir::State::status "$prefix/var/lib/dpkg/status";
            Dir::Cache "$prefix/var/cache/apt/";
            Dir::Log "$prefix/var/log/apt/";
            Dir::Etc "$prefix/etc/apt/";
            Dir::Etc::SourceList "$prefix/etc/apt/sources.list";
            Dir::Etc::SourceParts "";
            Dir::Bin::dpkg "$prefix/bin/dpkg";
            Dir::Bin::Methods "$prefix/lib/apt/methods/";
            Dir::Bin::apt-key "$prefix/bin/apt-key";
            Dpkg::Options:: "--force-configure-any";
            Dpkg::Options:: "--force-bad-path";
            Dpkg::Options:: "--instdir=$prefix";
            """.trimIndent() + "\n"
        )

        File(prefix, "var/log/apt").mkdirs()

        val sourcesList = File(prefix, "etc/apt/sources.list")
        if (sourcesList.exists()) {
            val content = sourcesList.readText()
            sourcesList.writeText(
                content
                    .replace("com.termux", "com.contentstudio.app")
            )
        }

        val dpkgStatus = File(prefix, "var/lib/dpkg/status")
        if (dpkgStatus.exists()) {
            val content = dpkgStatus.readText()
            dpkgStatus.writeText(content.replace(termuxPrefix, prefix))
        }

        File(prefix, "var/lib/dpkg/info").mkdirs()
        File(prefix, "var/lib/dpkg/updates").mkdirs()
        File(prefix, "var/lib/dpkg/triggers").mkdirs()
        File(prefix, "var/cache/apt/archives/partial").mkdirs()
        File(prefix, "var/lib/apt/lists/partial").mkdirs()

        val dpkgInfoDir = File(prefix, "var/lib/dpkg/info")
        if (dpkgInfoDir.isDirectory) {
            dpkgInfoDir.listFiles()?.forEach { file ->
                if (file.name.endsWith(".list")) {
                    try {
                        val text = file.readText()
                        if (text.contains(termuxPrefix)) {
                            file.writeText(text.replace(termuxPrefix, prefix))
                        }
                    } catch (e: Exception) {
                        Log.w(TAG, "Gagal memperbaiki ${file.name}: ${e.message}")
                    }
                }
            }
        }
    }

    private fun readEntryBounded(zip: ZipInputStream, maxBytes: Long): ByteArray {
        val output = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        var total = 0L
        while (true) {
            val count = zip.read(buffer)
            if (count == -1) break
            total += count
            if (total > maxBytes) throw RuntimeException("SYMLINKS.txt melebihi batas ukuran")
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    private fun isWithin(root: File, candidate: File): Boolean {
        val rootPath = root.canonicalPath.trimEnd(File.separatorChar)
        val candidatePath = candidate.canonicalPath
        return candidatePath.startsWith(rootPath + File.separator)
    }
    private fun shouldBeExecutable(entryName: String): Boolean {
        return entryName.startsWith("bin/") ||
            entryName.startsWith("libexec/") ||
            entryName.startsWith("lib/apt/methods/") ||
            entryName.startsWith("lib/bash/") ||
            entryName.endsWith(".so") ||
            entryName.contains("/bin/")
    }

    private fun ensureParentDir(dir: File) {
        if (!dir.isDirectory && !dir.mkdirs()) {
            if (!dir.isDirectory) {
                throw RuntimeException("Tidak dapat membuat direktori: ${dir.absolutePath}")
            }
        }
    }

    private fun determineArchName(): String {
        for (abi in Build.SUPPORTED_ABIS) {
            when (abi) {
                "arm64-v8a" -> return "aarch64"
                "armeabi-v7a" -> return "arm"
                "x86_64" -> return "x86_64"
                "x86" -> return "i686"
            }
        }
        throw RuntimeException(
            "Arsitektur CPU tidak didukung: ${Build.SUPPORTED_ABIS.joinToString()}"
        )
    }

    private fun isSymlink(file: File): Boolean {
        return try {
            Os.readlink(file.absolutePath)
            true
        } catch (_: Exception) {
            false
        }
    }

    private fun deleteRecursive(fileOrDir: File) {
        // Never recurse through a symlink: isDirectory follows directory symlinks.
        if (fileOrDir.isDirectory && !isSymlink(fileOrDir)) {
            fileOrDir.listFiles()?.forEach { child ->
                deleteRecursive(child)
            }
        }
        if (fileOrDir.exists() || isSymlink(fileOrDir)) {
            if (!fileOrDir.delete()) {
                throw RuntimeException("Gagal menghapus path bootstrap: " + fileOrDir.absolutePath)
            }
        }
    }
}
