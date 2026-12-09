package com.contentstudio.app.runtime

import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream

/**
 * Publishes packaged runtime assets without truncating the last-known-good copy.
 * The temporary file is created beside the destination so rename stays on one
 * filesystem and readers see either the old complete file or the new complete file.
 */
internal object AtomicAssetCopier {
    fun copy(
        input: InputStream,
        destination: File,
        rename: (File, File) -> Boolean = { source, target -> source.renameTo(target) },
    ) {
        input.use { source ->
            val target = destination.absoluteFile
            val parent = target.parentFile
                ?: throw IOException("Asset destination has no parent directory: $target")
            if (!parent.exists() && !parent.mkdirs() && !parent.isDirectory) {
                throw IOException("Could not create asset destination directory: $parent")
            }
            if (!parent.isDirectory) {
                throw IOException("Asset destination parent is not a directory: $parent")
            }

            val temp = File.createTempFile(".${target.name}.", ".tmp", parent)
            try {
                FileOutputStream(temp).use { output ->
                    source.copyTo(output)
                    output.flush()
                    output.fd.sync()
                }
                if (!temp.isFile || temp.length() <= 0L) {
                    throw IOException("Packaged asset is empty: ${target.name}")
                }
                if (!rename(temp, target)) {
                    throw IOException("Could not atomically publish packaged asset: ${target.name}")
                }
            } finally {
                if (temp.exists() && !temp.delete()) {
                    temp.deleteOnExit()
                }
            }
        }
    }
}
