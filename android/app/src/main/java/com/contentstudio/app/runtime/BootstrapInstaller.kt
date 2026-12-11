package com.contentstudio.app.runtime

import android.content.Context
import android.os.Build
import android.system.Os
import android.util.Log
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.util.zip.ZipInputStream

/**
 * Mengekstrak arsip Termux bootstrap dari assets APK ke direktori data privat aplikasi,
 * membangun symlink dari SYMLINKS.txt, dan menyesuaikan konfigurasi apt/dpkg.
 * Diadaptasi dari implementasi MIT AnyClaw BootstrapInstaller.kt.
 */
/**
 * A bootstrap is usable only when the shell, package manager and its state
 * files are present and every required executable resolves inside this app's
 * private prefix. A lone bin/sh entry is not proof of a healthy installation.
 */
internal fun isBootstrapHealthy(prefixDir: File): Boolean {
    return try {
        if (!prefixDir.isDirectory) return false
        val prefix = prefixDir.canonicalFile.toPath()
        val executables = listOf("bin/sh", "bin/apt", "bin/dpkg")
        for (relative in executables) {
            val file = File(prefixDir, relative)
            if (!file.isFile || !file.canExecute()) return false
            if (!file.canonicalFile.toPath().startsWith(prefix)) return false
        }
        val requiredFiles = listOf("etc/apt/apt.conf", "var/lib/dpkg/status")
        for (relative in requiredFiles) {
            val file = File(prefixDir, relative)
            if (!file.isFile || !file.canonicalFile.toPath().startsWith(prefix)) return false
        }
        true
    } catch (_: Exception) {
        false
    }
}

internal fun buildBootstrapAptConfig(prefix: String): String =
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
    Acquire::https::CAInfo "$prefix/etc/tls/cert.pem";
    Acquire::https::Verify-Peer "true";
    Acquire::https::Verify-Host "true";
    Dpkg::Options:: "--force-configure-any";
    Dpkg::Options:: "--force-bad-path";
    Dpkg::Options:: "--instdir=$prefix";
    """.trimIndent() + "\n"

internal fun rewriteBootstrapShebang(content: String, prefix: String): String {
    if (!content.startsWith("#!")) return content

    val firstNewline = content.indexOf('\n')
    val firstLine = if (firstNewline >= 0) content.substring(0, firstNewline) else content
    val rest = if (firstNewline >= 0) content.substring(firstNewline) else ""
    val termuxBin = "/data/data/com.termux/files/usr/bin/"
    val newBin = "$prefix/bin/"
    var patchedLine = firstLine

    if (patchedLine.contains(termuxBin)) {
        patchedLine = patchedLine.replace(termuxBin, newBin)
    }
    if (patchedLine.startsWith("#!/usr/bin/env ")) {
        patchedLine = patchedLine.replaceFirst("#!/usr/bin/env ", "#!$prefix/bin/env ")
    } else if (patchedLine.startsWith("#!/usr/bin/")) {
        patchedLine = patchedLine.replaceFirst("#!/usr/bin/", "#!$prefix/bin/")
    }

    return patchedLine + rest
}

/**
 * Identifies a shebang using at most two bytes. Large ELF executables must never
 * be loaded into a byte array just to decide whether their first line is a script.
 */
internal fun hasBootstrapShebang(input: InputStream): Boolean {
    val first = input.read()
    if (first != '#'.code) return false
    return input.read() == '!'.code
}

/**
 * Rewrites only a bounded first line, then streams the rest of the file through
 * unchanged. Returns false without writing output when no safe rewrite is needed.
 */
internal fun rewriteBootstrapShebangStream(
    input: InputStream,
    output: OutputStream,
    prefix: String,
): Boolean {
    val firstLine = ByteArrayOutputStream(128)
    var foundNewline = false
    while (true) {
        val next = input.read()
        if (next < 0) break
        if (next == '\n'.code) {
            foundNewline = true
            break
        }
        if (firstLine.size() >= 8192) return false
        firstLine.write(next)
    }

    val originalLine = firstLine.toString(Charsets.UTF_8.name())
    if (!originalLine.startsWith("#!")) return false
    val rewrittenLine = rewriteBootstrapShebang(originalLine, prefix)
    if (rewrittenLine == originalLine) return false

    output.write(rewrittenLine.toByteArray(Charsets.UTF_8))
    if (foundNewline) output.write('\n'.code)
    input.copyTo(output)
    return true
}

internal fun rewriteTermuxPrefixSymlinkTarget(
    target: String,
    termuxPrefix: String,
    appPrefix: String,
): String? {
    val oldPrefix = termuxPrefix.trimEnd('/')
    val newPrefix = appPrefix.trimEnd('/')
    require(oldPrefix.startsWith("/") && newPrefix.startsWith("/")) {
        "Prefix symlink harus berupa path absolut"
    }
    val suffix = when {
        target == oldPrefix -> ""
        target.startsWith("$oldPrefix/") -> target.removePrefix(oldPrefix)
        else -> return null
    }
    require(suffix.split('/').none { it == ".." }) {
        "Target symlink paket berisi parent traversal"
    }
    return newPrefix + suffix
}

internal fun buildTermuxPrefixSymlinkRelocationCommand(
    prefix: String,
    termuxPrefix: String = "/data/data/com.termux/files/usr",
): String {
    require(prefix.startsWith("/") && prefix.none {
        it == '"' || it.code == 0 || it.code == 10 || it.code == 13 ||
            it.code == 36 || it.code == 39 || it.code == 92 || it.code == 96
    }) { "App prefix symlink tidak valid" }
    require(termuxPrefix.startsWith("/") && termuxPrefix.none {
        it == '"' || it.code == 0 || it.code == 10 || it.code == 13 ||
            it.code == 36 || it.code == 39 || it.code == 92 || it.code == 96
    }) { "Termux prefix symlink tidak valid" }

    return """
        find "$prefix" -type l -exec sh -c '
            termux_prefix="${'$'}1"
            app_prefix="${'$'}2"
            shift 2
            for link do
                target="$(readlink "${'$'}link")" || exit 1
                case "${'$'}target" in
                    "${'$'}termux_prefix") suffix="" ;;
                    "${'$'}termux_prefix"/*) suffix="${'$'}{target#"${'$'}termux_prefix"}" ;;
                    *) continue ;;
                esac
                case "/${'$'}{suffix#/}/" in
                    *"/../"*)
                        echo "Target symlink package parent traversal keluar dari prefix: ${'$'}link -> ${'$'}target" >&2
                        exit 1
                        ;;
                esac
                ln -sfn "${'$'}app_prefix${'$'}suffix" "${'$'}link" || exit 1
            done
        ' sh "$termuxPrefix" "$prefix" {} +
    """.trimIndent()
}
internal fun buildTermuxExecutableVerificationCommand(
    prefix: String,
    executables: List<String>,
): String {
    require(prefix.startsWith("/") && prefix.none { it.code in setOf(0, 10, 13, 34, 36, 39, 92, 96) }) {
        "Prefix executable Termux tidak valid"
    }
    require(executables.isNotEmpty() && executables.all { it.matches(Regex("[A-Za-z0-9_.+-]+")) }) {
        "Nama executable Termux tidak valid"
    }
    return executables.joinToString("\n") { executable ->
        """
        chmod 755 "$prefix/bin/$executable"
        if [ ! -x "$prefix/bin/$executable" ]; then
            echo "Executable paket tidak ditemukan: $prefix/bin/$executable"
            ls -l "$prefix/bin/$executable" 2>&1 || true
            exit 1
        fi
        "$prefix/bin/$executable" -version || {
            echo "Verifikasi executable gagal: $prefix/bin/$executable"
            if command -v ldd >/dev/null 2>&1; then
                echo "Diagnostik dependency ldd untuk $prefix/bin/$executable:"
                LD_LIBRARY_PATH="$prefix/lib" ldd "$prefix/bin/$executable" 2>&1 || true
            fi
            exit 1
        }
        """.trimIndent()
    }
}

internal fun buildTermuxPackageExtractionCommand(
    prefix: String,
    packageNames: String,
    stageName: String,
    executables: List<String>,
): String {
    require(prefix.startsWith("/") && prefix.none { it.code in setOf(0, 10, 13, 34, 36, 39, 92, 96) }) {
        "Prefix paket Termux tidak valid"
    }
    val packages = packageNames.trim().split(Regex("\\s+"))
    require(packages.isNotEmpty() && packages.all { it.matches(Regex("[a-z0-9+.-]+")) }) {
        "Nama paket Termux tidak valid"
    }
    require(stageName.matches(Regex("[A-Za-z0-9_-]+"))) { "Nama direktori staging paket tidak valid" }
    require(executables.isNotEmpty() && executables.all { it.matches(Regex("[A-Za-z0-9_.+-]+")) }) {
        "Nama executable Termux tidak valid"
    }
    val termuxPrefix = "/data/data/com.termux/files/usr"
    val relocatePackageSymlinks = buildTermuxPrefixSymlinkRelocationCommand(prefix, termuxPrefix)
    val verifyExecutables = buildTermuxExecutableVerificationCommand(prefix, executables)
    return """
        set -eu
        cd "$prefix/tmp"
        rm -rf "$stageName"
        rm -f "$prefix/var/cache/apt/archives/"*.deb "$prefix/tmp/"*.deb
        apt-get update 2>&1
        apt-get install -y --no-install-recommends --download-only --reinstall ${packages.joinToString(" ")} 2>&1
        mkdir -p "$stageName"
        found_deb=0
        for deb in "$prefix/var/cache/apt/archives/"*.deb "$prefix/tmp/"*.deb; do
            if [ -f "${'deb" ]; then
                echo "Mengekstrak __KOTLIN_DOLLAR__(basename "__KOTLIN_DOLLAR__deb")..."
                dpkg-deb -x "__KOTLIN_DOLLAR__deb" "$stageName/" 2>&1
                found_deb=1
            fi
        done
        [ "__KOTLIN_DOLLAR__found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}
}deb" ]; then
                echo "Mengekstrak ${'(basename "__KOTLIN_DOLLAR__deb")..."
                dpkg-deb -x "__KOTLIN_DOLLAR__deb" "$stageName/" 2>&1
                found_deb=1
            fi
        done
        [ "__KOTLIN_DOLLAR__found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}
}(basename "${'deb")..."
                dpkg-deb -x "__KOTLIN_DOLLAR__deb" "$stageName/" 2>&1
                found_deb=1
            fi
        done
        [ "__KOTLIN_DOLLAR__found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}
}deb")..."
                dpkg-deb -x "${'deb" "$stageName/" 2>&1
                found_deb=1
            fi
        done
        [ "__KOTLIN_DOLLAR__found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}
}deb" "$stageName/" 2>&1
                found_deb=1
            fi
        done
        [ "${'found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}
}found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}
internal fun rewriteBootstrapAptSources(content: String): String {
    val rewritten = content
        .replace("https://packages-cf.termux.dev", "https://packages.termux.dev")
        .replace("com.termux", "com.contentstudio.app")
    val insecureDeb = Regex("(?im)^\\s*deb(?:-src)?\\s+(?:\\[[^\\r\\n]*\\]\\s+)?http://").containsMatchIn(rewritten)
    val insecureDeb822 = Regex("(?im)^\\s*URIs:\\s*http://").containsMatchIn(rewritten)
    val trustedOverride = Regex("(?i)\\btrusted\\s*=\\s*yes\\b").containsMatchIn(rewritten) ||
        Regex("(?im)^\\s*Trusted:\\s*yes\\s*$").containsMatchIn(rewritten)
    require(!insecureDeb && !insecureDeb822 && !trustedOverride) {
        "Repositori APT tidak aman ditolak; gunakan HTTPS dan signature verification."
    }
    return rewritten
}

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
        return isBootstrapHealthy(File(paths.prefixDir))
    }

    /**
     * Resolve an archive member without allowing absolute paths, parent traversal,
     * or canonical-path escape from the fresh staging directory.
     *
     * Termux SYMLINKS.txt commonly prefixes relative link paths with "./".
     * A current-directory segment is harmless and canonicalizes within staging;
     * ".." is always rejected before canonicalization to prevent extraction escape.
     */
    internal fun resolveArchiveEntryPath(stagingRoot: File, entryName: String): File {
        require(entryName.isNotBlank()) { "Nama entry bootstrap kosong" }
        require(!entryName.startsWith("/") && !entryName.startsWith("\\")) {
            "Path absolut ditolak dalam arsip bootstrap: $entryName"
        }
        require(!entryName.matches(Regex("^[A-Za-z]:.*"))) {
            "Path berawalan drive ditolak dalam arsip bootstrap: $entryName"
        }
        require(!entryName.any { it.code == 0 } && !entryName.contains("\\")) {
            "Path entry bootstrap mengandung karakter tidak valid"
        }
        require(entryName.split('/').none { it == ".." }) {
            "Segmen parent traversal ditolak dalam arsip bootstrap: $entryName"
        }

        val root = stagingRoot.canonicalFile
        val candidate = File(root, entryName).canonicalFile
        val rootPrefix = root.path.trimEnd(File.separatorChar) + File.separator
        require(candidate.path.startsWith(rootPrefix)) {
            "Entry bootstrap keluar dari staging directory: $entryName"
        }
        return candidate
    }

    private fun resolveSymlinkPath(stagingRoot: File, relativeLinkPath: String): File =
        resolveArchiveEntryPath(stagingRoot, relativeLinkPath)

    /**
     * Constrain a manifest symlink target to the staging prefix (relative links)
     * or the final app-private prefix (absolute Termux-prefix links).
     *
     * The check is lexical and component-aware: relative targets such as ../lib/x
     * remain valid when they normalize within staging, but cannot walk above it.
     */
    internal fun validateSymlinkTarget(
        stagingRoot: File,
        linkFile: File,
        target: String,
        finalPrefix: File,
    ): String {
        require(target.isNotBlank()) { "Target symlink bootstrap kosong" }
        require(!target.any { it.code == 0 } && !target.contains("\\")) {
            "Target symlink bootstrap mengandung karakter tidak valid"
        }

        val stagingPath = stagingRoot.canonicalFile.toPath().toAbsolutePath().normalize()
        val linkPath = linkFile.absoluteFile.toPath().normalize()
        require(linkPath.startsWith(stagingPath)) {
            "Lokasi symlink keluar dari direktori staging"
        }

        val targetPath = File(target).toPath()
        if (targetPath.isAbsolute) {
            val finalPrefixPath = finalPrefix.absoluteFile.toPath().normalize()
            val normalizedTarget = targetPath.normalize()
            require(normalizedTarget.startsWith(finalPrefixPath)) {
                "Target symlink absolut harus berada di prefix privat aplikasi"
            }
        } else {
            val parent = linkPath.parent
                ?: throw IllegalArgumentException("Parent symlink bootstrap tidak valid")
            val resolvedTarget = parent.resolve(targetPath).normalize()
            require(resolvedTarget.startsWith(stagingPath)) {
                "Target symlink relatif keluar dari direktori staging"
            }
        }
        return target
    }

    fun install(
        context: Context,
        onProgress: (String) -> Unit = {},
    ) {
        val paths = getPaths(context)
        val prefixFile = File(paths.prefixDir)

        if (isBootstrapHealthy(prefixFile)) {
            Log.i(TAG, "Bootstrap sudah terpasang di ${paths.prefixDir}")
            File(paths.homeDir).mkdirs()
            File(paths.tmpDir).mkdirs()
            return
        }

        onProgress("Mengekstrak arsip Linux bootstrap...")

        val stagingPath = "${paths.filesDir}/usr-staging"
        val stagingFile = File(stagingPath)

        if (stagingFile.exists()) {
            deleteRecursive(stagingFile)
        }

        val archName = determineArchName()
        val assetName = "bootstrap-$archName.zip"
        val termuxPrefix = "/data/data/com.termux/files/usr"

        Log.i(TAG, "Mengekstrak $assetName ke $stagingPath")

        val buffer = ByteArray(8192)
        val symlinks = mutableListOf<Pair<String, String>>()

        context.assets.open(assetName).use { assetStream ->
            ZipInputStream(assetStream).use { zip ->
                var entry = zip.nextEntry
                while (entry != null) {
                    if (entry.name == "SYMLINKS.txt") {
                        // Read only the current ZIP entry. A BufferedReader directly over
                        // ZipInputStream may prefetch bytes belonging to the next entry.
                        val manifest = String(zip.readBytes(), Charsets.UTF_8).trimEnd('\r', '\n')
                        val seenLinkPaths = mutableSetOf<String>()
                        manifest.lineSequence().forEach { rawLine ->
                            val separator = rawLine.indexOf('\u2190')
                            require(separator > 0 && separator == rawLine.lastIndexOf('\u2190') &&
                                separator < rawLine.lastIndex) {
                                "Baris SYMLINKS.txt tidak valid: $rawLine"
                            }
                            var target = rawLine.substring(0, separator).trim()
                            val relativeLinkPath = rawLine.substring(separator + 1).trim()
                            require(target.isNotEmpty() && !target.any { it.code == 0 }) {
                                "Target symlink bootstrap tidak valid"
                            }
                            val linkFile = resolveSymlinkPath(stagingFile, relativeLinkPath)
                            require(seenLinkPaths.add(linkFile.path)) {
                                "Path symlink duplikat dalam SYMLINKS.txt: $relativeLinkPath"
                            }
                            if (target == termuxPrefix || target.startsWith("$termuxPrefix/")) {
                                target = paths.prefixDir + target.removePrefix(termuxPrefix)
                            }
                            target = validateSymlinkTarget(stagingFile, linkFile, target, prefixFile)
                            symlinks.add(target to linkFile.absolutePath)
                            linkFile.parentFile?.let(::ensureParentDir)
                        }
                    } else {
                        val targetFile = resolveArchiveEntryPath(stagingFile, entry.name)
                        val isDir = entry.isDirectory

                        ensureParentDir(if (isDir) targetFile else targetFile.parentFile!!)
                        if (isDir) {
                            targetFile.mkdirs()
                        } else {
                            FileOutputStream(targetFile).use { out ->
                                var len = zip.read(buffer)
                                while (len != -1) {
                                    out.write(buffer, 0, len)
                                    len = zip.read(buffer)
                                }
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
            // Re-check immediately before mutation; do not silently continue with a
            // partially installed bootstrap if a symlink cannot be created.
            require(resolveSymlinkPath(stagingFile, linkFile.relativeTo(stagingFile).path) == linkFile.canonicalFile) {
                "Path symlink bootstrap tidak aman: $linkPath"
            }
            validateSymlinkTarget(stagingFile, linkFile, target, prefixFile)
            if (linkFile.exists() || linkFile.isDirectory) {
                deleteRecursive(linkFile)
            }
            Os.symlink(target, linkPath)
            // Verify the link itself, not its target: absolute links to the final
            // prefix are intentionally dangling until staging is renamed into place.
            require(Os.readlink(linkPath) == target) {
                "Symlink bootstrap gagal dibuat sesuai target: $linkPath"
            }
        }

        if (prefixFile.exists()) {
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
        aptConf.writeText(buildBootstrapAptConfig(prefix))

        File(prefix, "var/log/apt").mkdirs()

        val sourcesList = File(prefix, "etc/apt/sources.list")
        if (sourcesList.exists()) {
            val content = sourcesList.readText()
            sourcesList.writeText(rewriteBootstrapAptSources(content))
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

    private fun deleteRecursive(fileOrDir: File) {
        if (fileOrDir.isDirectory) {
            fileOrDir.listFiles()?.forEach { child ->
                deleteRecursive(child)
            }
        }
        fileOrDir.delete()
    }
}

    }) { "Prefix executable Termux tidak valid" }
    require(executables.isNotEmpty() && executables.all {
        it.matches(Regex("[A-Za-z0-9_.+-]+"))
    }) { "Nama executable Termux tidak valid" }

    return executables.joinToString("\n") { executable ->
        """
        mkdir -p "$prefix/tmp"
        chmod 755 "$prefix/bin/$executable"
        if [ ! -x "$prefix/bin/$executable" ]; then
            echo "Executable paket tidak ditemukan atau tidak executable: $prefix/bin/$executable"
            ls -l "$prefix/bin/$executable" 2>&1 || true
            exit 1
        fi
        verify_log="$prefix/tmp/$executable.verify.log"
        if "$prefix/bin/$executable" -version > "$verify_log" 2>&1; then
            rm -f "$verify_log"
        else
            verify_status=$?
            echo "Verifikasi executable gagal (exit=$verify_status): $prefix/bin/$executable"
            cat "$verify_log" 2>&1 || true
            if command -v ldd >/dev/null 2>&1; then
                echo "Diagnostik dependency ldd untuk $prefix/bin/$executable:"
                LD_LIBRARY_PATH="$prefix/lib" ldd "$prefix/bin/$executable" 2>&1 || true
            fi
            ls -l "$prefix/bin/$executable" 2>&1 || true
            exit "$verify_status"
        fi
        """.trimIndent()
    }
}

internal fun buildTermuxPackageExtractionCommand(
    prefix: String,
    packageNames: String,
    stageName: String,
    executables: List<String>,
): String {
    require(prefix.startsWith("/") && prefix.none { it == '"' || it == '\n' || it == '\r' || it.code == 96 || it == '$' }) {
        "Prefix paket Termux tidak valid"
    }
    val packages = packageNames.trim().split(Regex("\\s+"))
    require(packages.isNotEmpty() && packages.all { it.matches(Regex("[a-z0-9+.-]+")) }) {
        "Nama paket Termux tidak valid"
    }
    require(stageName.matches(Regex("[A-Za-z0-9_-]+"))) {
        "Nama direktori staging paket tidak valid"
    }
    require(executables.isNotEmpty() && executables.all { it.matches(Regex("[A-Za-z0-9_.+-]+")) }) {
        "Nama executable paket tidak valid"
    }

    val termuxPrefix = "/data/data/com.termux/files/usr"
    val relocatePackageSymlinks = buildTermuxPrefixSymlinkRelocationCommand(prefix, termuxPrefix)
    val verifyExecutables = buildTermuxExecutableVerificationCommand(prefix, executables)

    return """
        set -eu
        cd "$prefix/tmp"
        rm -rf "$stageName"
        rm -f "$prefix/var/cache/apt/archives/"*.deb "$prefix/tmp/"*.deb
        apt-get update 2>&1
        apt-get install -y --no-install-recommends --download-only --reinstall ${packages.joinToString(" ")} 2>&1
        mkdir -p "$stageName"
        found_deb=0
        for deb in "$prefix/var/cache/apt/archives/"*.deb "$prefix/tmp/"*.deb; do
            if [ -f "${'$'}deb" ]; then
                echo "Mengekstrak ${'$'}(basename "${'$'}deb")..."
                dpkg-deb -x "${'$'}deb" "$stageName/" 2>&1
                found_deb=1
            fi
        done
        [ "${'$'}found_deb" -eq 1 ] || {
            echo "Tidak ada paket .deb yang berhasil diunduh untuk ${packages.joinToString(", ")}."
            exit 1
        }
        if [ -d "$stageName$termuxPrefix" ]; then
            cp -af "$stageName$termuxPrefix/." "$prefix/"
        elif [ -d "$stageName/usr" ]; then
            cp -af "$stageName/usr/." "$prefix/"
        else
            echo "Struktur paket Termux tidak dikenali di $stageName."
            exit 1
        fi
        $relocatePackageSymlinks
        $verifyExecutables
        rm -rf "$stageName"
        rm -f "$prefix/tmp/"*.deb "$prefix/var/cache/apt/archives/"*.deb
    """.trimIndent()
}

internal fun rewriteBootstrapAptSources(content: String): String {
    val rewritten = content
        .replace("https://packages-cf.termux.dev", "https://packages.termux.dev")
        .replace("com.termux", "com.contentstudio.app")
    val insecureDeb = Regex("(?im)^\\s*deb(?:-src)?\\s+(?:\\[[^\\r\\n]*\\]\\s+)?http://").containsMatchIn(rewritten)
    val insecureDeb822 = Regex("(?im)^\\s*URIs:\\s*http://").containsMatchIn(rewritten)
    val trustedOverride = Regex("(?i)\\btrusted\\s*=\\s*yes\\b").containsMatchIn(rewritten) ||
        Regex("(?im)^\\s*Trusted:\\s*yes\\s*$").containsMatchIn(rewritten)
    require(!insecureDeb && !insecureDeb822 && !trustedOverride) {
        "Repositori APT tidak aman ditolak; gunakan HTTPS dan signature verification."
    }
    return rewritten
}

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
        return isBootstrapHealthy(File(paths.prefixDir))
    }

    /**
     * Resolve an archive member without allowing absolute paths, parent traversal,
     * or canonical-path escape from the fresh staging directory.
     *
     * Termux SYMLINKS.txt commonly prefixes relative link paths with "./".
     * A current-directory segment is harmless and canonicalizes within staging;
     * ".." is always rejected before canonicalization to prevent extraction escape.
     */
    internal fun resolveArchiveEntryPath(stagingRoot: File, entryName: String): File {
        require(entryName.isNotBlank()) { "Nama entry bootstrap kosong" }
        require(!entryName.startsWith("/") && !entryName.startsWith("\\")) {
            "Path absolut ditolak dalam arsip bootstrap: $entryName"
        }
        require(!entryName.matches(Regex("^[A-Za-z]:.*"))) {
            "Path berawalan drive ditolak dalam arsip bootstrap: $entryName"
        }
        require(!entryName.any { it.code == 0 } && !entryName.contains("\\")) {
            "Path entry bootstrap mengandung karakter tidak valid"
        }
        require(entryName.split('/').none { it == ".." }) {
            "Segmen parent traversal ditolak dalam arsip bootstrap: $entryName"
        }

        val root = stagingRoot.canonicalFile
        val candidate = File(root, entryName).canonicalFile
        val rootPrefix = root.path.trimEnd(File.separatorChar) + File.separator
        require(candidate.path.startsWith(rootPrefix)) {
            "Entry bootstrap keluar dari staging directory: $entryName"
        }
        return candidate
    }

    private fun resolveSymlinkPath(stagingRoot: File, relativeLinkPath: String): File =
        resolveArchiveEntryPath(stagingRoot, relativeLinkPath)

    /**
     * Constrain a manifest symlink target to the staging prefix (relative links)
     * or the final app-private prefix (absolute Termux-prefix links).
     *
     * The check is lexical and component-aware: relative targets such as ../lib/x
     * remain valid when they normalize within staging, but cannot walk above it.
     */
    internal fun validateSymlinkTarget(
        stagingRoot: File,
        linkFile: File,
        target: String,
        finalPrefix: File,
    ): String {
        require(target.isNotBlank()) { "Target symlink bootstrap kosong" }
        require(!target.any { it.code == 0 } && !target.contains("\\")) {
            "Target symlink bootstrap mengandung karakter tidak valid"
        }

        val stagingPath = stagingRoot.canonicalFile.toPath().toAbsolutePath().normalize()
        val linkPath = linkFile.absoluteFile.toPath().normalize()
        require(linkPath.startsWith(stagingPath)) {
            "Lokasi symlink keluar dari direktori staging"
        }

        val targetPath = File(target).toPath()
        if (targetPath.isAbsolute) {
            val finalPrefixPath = finalPrefix.absoluteFile.toPath().normalize()
            val normalizedTarget = targetPath.normalize()
            require(normalizedTarget.startsWith(finalPrefixPath)) {
                "Target symlink absolut harus berada di prefix privat aplikasi"
            }
        } else {
            val parent = linkPath.parent
                ?: throw IllegalArgumentException("Parent symlink bootstrap tidak valid")
            val resolvedTarget = parent.resolve(targetPath).normalize()
            require(resolvedTarget.startsWith(stagingPath)) {
                "Target symlink relatif keluar dari direktori staging"
            }
        }
        return target
    }

    fun install(
        context: Context,
        onProgress: (String) -> Unit = {},
    ) {
        val paths = getPaths(context)
        val prefixFile = File(paths.prefixDir)

        if (isBootstrapHealthy(prefixFile)) {
            Log.i(TAG, "Bootstrap sudah terpasang di ${paths.prefixDir}")
            File(paths.homeDir).mkdirs()
            File(paths.tmpDir).mkdirs()
            return
        }

        onProgress("Mengekstrak arsip Linux bootstrap...")

        val stagingPath = "${paths.filesDir}/usr-staging"
        val stagingFile = File(stagingPath)

        if (stagingFile.exists()) {
            deleteRecursive(stagingFile)
        }

        val archName = determineArchName()
        val assetName = "bootstrap-$archName.zip"
        val termuxPrefix = "/data/data/com.termux/files/usr"

        Log.i(TAG, "Mengekstrak $assetName ke $stagingPath")

        val buffer = ByteArray(8192)
        val symlinks = mutableListOf<Pair<String, String>>()

        context.assets.open(assetName).use { assetStream ->
            ZipInputStream(assetStream).use { zip ->
                var entry = zip.nextEntry
                while (entry != null) {
                    if (entry.name == "SYMLINKS.txt") {
                        // Read only the current ZIP entry. A BufferedReader directly over
                        // ZipInputStream may prefetch bytes belonging to the next entry.
                        val manifest = String(zip.readBytes(), Charsets.UTF_8).trimEnd('\r', '\n')
                        val seenLinkPaths = mutableSetOf<String>()
                        manifest.lineSequence().forEach { rawLine ->
                            val separator = rawLine.indexOf('\u2190')
                            require(separator > 0 && separator == rawLine.lastIndexOf('\u2190') &&
                                separator < rawLine.lastIndex) {
                                "Baris SYMLINKS.txt tidak valid: $rawLine"
                            }
                            var target = rawLine.substring(0, separator).trim()
                            val relativeLinkPath = rawLine.substring(separator + 1).trim()
                            require(target.isNotEmpty() && !target.any { it.code == 0 }) {
                                "Target symlink bootstrap tidak valid"
                            }
                            val linkFile = resolveSymlinkPath(stagingFile, relativeLinkPath)
                            require(seenLinkPaths.add(linkFile.path)) {
                                "Path symlink duplikat dalam SYMLINKS.txt: $relativeLinkPath"
                            }
                            if (target == termuxPrefix || target.startsWith("$termuxPrefix/")) {
                                target = paths.prefixDir + target.removePrefix(termuxPrefix)
                            }
                            target = validateSymlinkTarget(stagingFile, linkFile, target, prefixFile)
                            symlinks.add(target to linkFile.absolutePath)
                            linkFile.parentFile?.let(::ensureParentDir)
                        }
                    } else {
                        val targetFile = resolveArchiveEntryPath(stagingFile, entry.name)
                        val isDir = entry.isDirectory

                        ensureParentDir(if (isDir) targetFile else targetFile.parentFile!!)
                        if (isDir) {
                            targetFile.mkdirs()
                        } else {
                            FileOutputStream(targetFile).use { out ->
                                var len = zip.read(buffer)
                                while (len != -1) {
                                    out.write(buffer, 0, len)
                                    len = zip.read(buffer)
                                }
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
            // Re-check immediately before mutation; do not silently continue with a
            // partially installed bootstrap if a symlink cannot be created.
            require(resolveSymlinkPath(stagingFile, linkFile.relativeTo(stagingFile).path) == linkFile.canonicalFile) {
                "Path symlink bootstrap tidak aman: $linkPath"
            }
            validateSymlinkTarget(stagingFile, linkFile, target, prefixFile)
            if (linkFile.exists() || linkFile.isDirectory) {
                deleteRecursive(linkFile)
            }
            Os.symlink(target, linkPath)
            // Verify the link itself, not its target: absolute links to the final
            // prefix are intentionally dangling until staging is renamed into place.
            require(Os.readlink(linkPath) == target) {
                "Symlink bootstrap gagal dibuat sesuai target: $linkPath"
            }
        }

        if (prefixFile.exists()) {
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
        aptConf.writeText(buildBootstrapAptConfig(prefix))

        File(prefix, "var/log/apt").mkdirs()

        val sourcesList = File(prefix, "etc/apt/sources.list")
        if (sourcesList.exists()) {
            val content = sourcesList.readText()
            sourcesList.writeText(rewriteBootstrapAptSources(content))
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

    private fun deleteRecursive(fileOrDir: File) {
        if (fileOrDir.isDirectory) {
            fileOrDir.listFiles()?.forEach { child ->
                deleteRecursive(child)
            }
        }
        fileOrDir.delete()
    }
}
