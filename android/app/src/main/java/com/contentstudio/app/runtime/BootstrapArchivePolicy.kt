package com.contentstudio.app.runtime

import java.io.File

/**
 * Path policy for the bundled Termux bootstrap archive.
 *
 * Archive entries are data, not trusted filesystem paths. Symlink targets are
 * separately constrained because Termux's SYMLINKS.txt intentionally contains
 * links to the private prefix and Android system library roots.
 */
internal object BootstrapArchivePolicy {
    private val allowedSystemRoots = listOf(
        File("/system"),
        File("/apex"),
        File("/vendor"),
        File("/odm"),
        File("/product"),
        File("/dev"),
    )

    fun resolveEntryFile(rootDir: File, entryName: String): File {
        require(entryName.isNotBlank()) { "Nama entri bootstrap kosong." }
        require(entryName.none { it == '\u0000' || it.code < 32 }) {
            "Nama entri bootstrap mengandung karakter kontrol."
        }
        require(!entryName.startsWith("/") && !entryName.startsWith("\\\\")) {
            "Path absolut dalam bootstrap ditolak."
        }
        require('\\' !in entryName) { "Pemisah path Windows dalam bootstrap ditolak." }

        val normalized = if (entryName.endsWith("/")) entryName.dropLast(1) else entryName
        require(normalized.isNotBlank() && !normalized.endsWith("/")) {
            "Nama direktori bootstrap tidak valid."
        }
        val parts = normalized.split("/")
        require(parts.none { it.isEmpty() || it == "." || it == ".." || ':' in it }) {
            "Path traversal atau path drive dalam bootstrap ditolak."
        }

        val root = rootDir.canonicalFile
        val target = File(root, normalized).canonicalFile
        require(target != root && isWithin(root, target)) {
            "Entri bootstrap keluar dari direktori staging."
        }
        return target
    }

    fun validateSymlinkTarget(
        stagingRoot: File,
        prefixRoot: File,
        linkFile: File,
        rawTarget: String,
        termuxPrefix: String,
    ): String {
        require(rawTarget.isNotBlank()) { "Target symlink bootstrap kosong." }
        require(rawTarget.none { it == '\u0000' || it.code < 32 || it == '\\' }) {
            "Target symlink bootstrap mengandung karakter tidak valid."
        }

        val prefix = prefixRoot.canonicalFile
        val rewritten = if (rawTarget == termuxPrefix || rawTarget.startsWith("$termuxPrefix/")) {
            prefix.path + rawTarget.removePrefix(termuxPrefix)
        } else {
            rawTarget
        }

        val targetFile = File(rewritten)
        val resolved = if (targetFile.isAbsolute) {
            targetFile.canonicalFile
        } else {
            File(linkFile.parentFile, rewritten).canonicalFile
        }

        val allowedRoots = listOf(stagingRoot.canonicalFile, prefix) +
            allowedSystemRoots.map { it.canonicalFile }
        require(allowedRoots.any { isWithin(it, resolved) }) {
            "Target symlink bootstrap keluar dari prefix atau direktori sistem yang diizinkan."
        }
        return rewritten
    }

    fun requireSecureAptSources(content: String): String {
        val rewritten = content.replace("com.termux", "com.contentstudio.app")
        val insecureLine = rewritten.lineSequence().firstOrNull { line ->
            val trimmed = line.trim()
            trimmed.isNotEmpty() &&
                !trimmed.startsWith("#") &&
                trimmed.contains("http://", ignoreCase = true)
        }
        require(insecureLine == null) {
            "Repository apt harus menggunakan HTTPS; sumber HTTP ditolak."
        }
        return rewritten
    }

    private fun isWithin(root: File, candidate: File): Boolean {
        val rootPath = root.path.trimEnd(File.separatorChar)
        val candidatePath = candidate.path
        return candidatePath == rootPath ||
            candidatePath.startsWith(rootPath + File.separator)
    }
}
