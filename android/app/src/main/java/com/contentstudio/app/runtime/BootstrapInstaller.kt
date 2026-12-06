package com.contentstudio.app.runtime

import android.content.Context
import android.os.Build
import android.system.Os
import android.system.OsConstants
import android.system.ErrnoException
import android.util.Log
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileOutputStream
import java.util.zip.ZipInputStream

/**
 * Mengekstrak arsip Termux bootstrap dari assets APK ke direktori data privat aplikasi,
 * membangun symlink dari SYMLINKS.txt, dan menyesuaikan konfigurasi apt/dpkg.
 * Diadaptasi dari implementasi MIT AnyClaw BootstrapInstaller.kt.
 */
object BootstrapInstaller {

    private const val TAG = "BootstrapInstaller"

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
        if (isSymbolicLink(prefix) || !prefix.isDirectory) return false
        return try {
            val canonicalPrefix = prefix.canonicalFile
            val shell = File(prefix, "bin/sh")
            if (!shell.exists()) {
                false
            } else {
                val shellPath = shell.canonicalFile.path
                shellPath.startsWith(canonicalPrefix.path.trimEnd(File.separatorChar) + File.separator)
            }
        } catch (_: Exception) {
            false
        }
    }

    fun install(
        context: Context,
        onProgress: (String) -> Unit = {},
    ) {
        val paths = getPaths(context)
        val prefixFile = File(paths.prefixDir)

        if (isBootstrapInstalled(context)) {
            Log.i(TAG, "Bootstrap sudah terpasang di ${paths.prefixDir}")
            File(paths.homeDir).mkdirs()
            File(paths.tmpDir).mkdirs()
            return
        }

        onProgress("Mengekstrak arsip Linux bootstrap...")

        val stagingPath = "${paths.filesDir}/usr-staging"
        val stagingFile = File(stagingPath)

        if (stagingFile.exists() || isSymbolicLink(stagingFile)) {
            deleteRecursive(stagingFile)
        }

        val archName = determineArchName()
        val assetName = "bootstrap-$archName.zip"
        val termuxPrefix = "/data/data/com.termux/files/usr"

        Log.i(TAG, "Mengekstrak $assetName ke $stagingPath")

        val buffer = ByteArray(8192)
        val symlinks = mutableListOf<Pair<String, String>>()
        val seenEntries = mutableSetOf<String>()
        val seenSymlinkPaths = mutableSetOf<String>()
        var entryCount = 0
        var totalUncompressedBytes = 0L
        val maxEntries = 50_000
        val maxTotalBytes = 512L * 1024L * 1024L
        val maxSingleEntryBytes = 128L * 1024L * 1024L
        val maxSymlinkMetadataBytes = 1024L * 1024L

        context.assets.open(assetName).use { assetStream ->
            ZipInputStream(assetStream).use { zip ->
                var entry = zip.nextEntry
                while (entry != null) {
                    entryCount += 1
                    if (entryCount > maxEntries) {
                        throw RuntimeException("Arsip bootstrap berisi terlalu banyak entri.")
                    }

                    val entryKey = entry.name.removeSuffix("/")
                    if (!seenEntries.add(entryKey)) {
                        throw RuntimeException("Entri bootstrap duplikat: " + entryKey)
                    }

                    if (entry.name == "SYMLINKS.txt") {
                        if (entry.size > maxSymlinkMetadataBytes) {
                            throw RuntimeException("Metadata symlink bootstrap terlalu besar.")
                        }
                        val symlinkBytes = ByteArrayOutputStream()
                        var metadataLength = 0L
                        var metadataChunk = zip.read(buffer)
                        while (metadataChunk != -1) {
                            metadataLength += metadataChunk
                            if (metadataLength > maxSymlinkMetadataBytes) {
                                throw RuntimeException("Metadata symlink bootstrap melewati batas ukuran.")
                            }
                            symlinkBytes.write(buffer, 0, metadataChunk)
                            metadataChunk = zip.read(buffer)
                        }
                        totalUncompressedBytes += metadataLength
                        if (totalUncompressedBytes > maxTotalBytes) {
                            throw RuntimeException("Arsip bootstrap melewati batas ukuran total.")
                        }
                        val metadataText = symlinkBytes.toString("UTF-8")
                        for (line in metadataText.lineSequence()) {
                            if (line.isBlank()) continue
                            val parts = line.split("\u2190")
                            if (parts.size != 2) {
                                throw RuntimeException("Format SYMLINKS.txt tidak valid.")
                            }
                            val linkFile = BootstrapArchivePolicy.resolveEntryFile(stagingFile, parts[1])
                            val target = BootstrapArchivePolicy.validateSymlinkTarget(
                                stagingFile,
                                prefixFile,
                                linkFile,
                                parts[0],
                                termuxPrefix,
                            )
                            if (!seenEntries.add(parts[1].removeSuffix("/"))) {
                                throw RuntimeException("Path symlink bertabrakan dengan entri arsip: " + parts[1])
                            }
                            if (!seenSymlinkPaths.add(linkFile.absolutePath)) {
                                throw RuntimeException("Path symlink bootstrap duplikat: " + parts[1])
                            }
                            symlinks.add(target to linkFile.absolutePath)
                            linkFile.parentFile?.let { ensureParentDir(it) }
                        }
                    } else {
                        if (entry.size > maxSingleEntryBytes) {
                            throw RuntimeException("File bootstrap terlalu besar: " + entry.name)
                        }
                        val targetFile = BootstrapArchivePolicy.resolveEntryFile(stagingFile, entry.name)
                        val isDir = entry.isDirectory

                        ensureParentDir(if (isDir) targetFile else targetFile.parentFile!!)
                        if (isDir) {
                            if (!targetFile.exists() && !targetFile.mkdirs()) {
                                throw RuntimeException("Gagal membuat direktori bootstrap: " + entry.name)
                            }
                        } else {
                            FileOutputStream(targetFile).use { out ->
                                var entryBytes = 0L
                                var len = zip.read(buffer)
                                while (len != -1) {
                                    entryBytes += len
                                    totalUncompressedBytes += len
                                    if (entryBytes > maxSingleEntryBytes || totalUncompressedBytes > maxTotalBytes) {
                                        throw RuntimeException("Ukuran hasil ekstraksi bootstrap melewati batas.")
                                    }
                                    out.write(buffer, 0, len)
                                    len = zip.read(buffer)
                                }
                            }
                            if (entry.size >= 0 && targetFile.length() != entry.size) {
                                throw RuntimeException("Ukuran entri bootstrap tidak cocok: " + entry.name)
                            }
                            if (shouldBeExecutable(entry.name)) {
                                Os.chmod(targetFile.absolutePath, 0b111_000_000)
                            }
                        }
                    }
                    entry = zip.nextEntry
                }
            }
        }

        if (symlinks.isEmpty()) {
            throw RuntimeException("SYMLINKS.txt tidak ditemukan di dalam arsip bootstrap")
        }

        onProgress("Membangun symlink sistem...")
        for ((target, linkPath) in symlinks) {
            val linkFile = File(linkPath)
            if (linkFile.exists() || isSymbolicLink(linkFile)) {
                throw RuntimeException("Path symlink bootstrap bertabrakan dengan file hasil ekstraksi: " + linkPath)
            }
            Os.symlink(target, linkPath)
        }

        if (prefixFile.exists() || isSymbolicLink(prefixFile)) {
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
            Acquire::AllowInsecureRepositories "false";
            Acquire::AllowDowngradeToInsecureRepositories "false";
            Acquire::https::Verify-Peer "true";
            Acquire::https::Verify-Host "true";
            """.trimIndent() + "\n"
        )

        File(prefix, "var/log/apt").mkdirs()

        val sourcesList = File(prefix, "etc/apt/sources.list")
        if (sourcesList.exists()) {
            val content = sourcesList.readText()
            sourcesList.writeText(BootstrapArchivePolicy.requireSecureAptSources(content))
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

    private fun isSymbolicLink(file: File): Boolean {
        return try {
            val mode = Os.lstat(file.absolutePath).st_mode
            (mode and OsConstants.S_IFMT) == OsConstants.S_IFLNK
        } catch (_: ErrnoException) {
            false
        }
    }

    private fun deleteRecursive(fileOrDir: File) {
        if (isSymbolicLink(fileOrDir)) {
            if (!fileOrDir.delete()) {
                throw RuntimeException("Gagal menghapus symlink bootstrap: " + fileOrDir.absolutePath)
            }
            return
        }
        if (fileOrDir.isDirectory) {
            fileOrDir.listFiles()?.forEach { child ->
                deleteRecursive(child)
            }
        }
        if (fileOrDir.exists() && !fileOrDir.delete()) {
            throw RuntimeException("Gagal menghapus path bootstrap: " + fileOrDir.absolutePath)
        }
    }
}
